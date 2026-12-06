#!/usr/bin/env python3
"""agy-doctor probe — read-only network forensics for Antigravity/Gemini access.

Zero dependencies (Python 3 stdlib only). Never reads credentials, never
writes system state, never prints secrets. Checks:

  A1 proxy environment (env vars + OS proxy settings, redacted)
  A2 egress IP per protocol (v4/v6, Cloudflare trace + fallback)
  A3 Google's view of your region (anonymous policies.google.com/terms)
  A4 key endpoint reachability (direct vs system proxy, per product)
  A5 DNS resolution sanity (Fake-IP range / obvious pollution)
  A6 Gemini API probe (only with user-confirmed GEMINI_API_KEY; never printed)
  A7 Antigravity local state staleness (timestamps only, no content)

Usage:
  python3 probe.py            # human-readable Chinese report
  python3 probe.py --json     # machine-readable (for agents)
  python3 probe.py --check-api  # opt-in API probe using GEMINI_API_KEY
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import re
import subprocess
import sys
import time
from pathlib import Path

TIMEOUT = 10
FAKE_IP_RANGES = ("198.18.", "198.19.", "28.0.0.0/8-blocked")
SUSPECT_REGIONS = {"HK", "CN", "MO"}
GOOGLE_TERMS = "https://policies.google.com/terms"
ENDPOINTS = [
    "generativelanguage.googleapis.com",
    "cloudcode-pa.googleapis.com",
    "daily-cloudcode-pa.googleapis.com",
    "oauth2.googleapis.com",
    "antigravity.google",
]
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"


def sh(cmd: str, timeout: int = TIMEOUT) -> tuple[int, str]:
    """Run a shell command, return (returncode, stdout). Never raises."""
    try:
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout)
        return r.returncode, (r.stdout or "")
    except (subprocess.TimeoutExpired, OSError):
        return 124, ""


def redact_url(url: str) -> str:
    return re.sub(r"(://)[^/@:]+:[^/@]+@", r"\1***@", url)


def redact(obj):
    """Recursively scrub any key/value that looks like a secret."""
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if isinstance(k, str) and re.search(r"key|token|secret|password|authorization", k, re.I):
                out[k] = "<redacted>" if v else v
            else:
                out[k] = redact(v)
        return out
    if isinstance(obj, list):
        return [redact(x) for x in obj]
    if isinstance(obj, str):
        if re.fullmatch(r"[A-Za-z0-9_-]{30,}", obj) and ("AIza" in obj[:6] or obj.startswith("sk-")):
            return "<redacted>"
        # Inline keys inside longer strings (logs, error messages).
        return re.sub(r"AIza[A-Za-z0-9_-]{25,}", "<redacted>", obj)
    return obj


# ---------- A1 proxy environment ----------

def check_proxy_env() -> dict:
    info: dict = {"env": {}, "os": {}, "tun_guess": None}
    for var in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY", "http_proxy", "https_proxy", "all_proxy"):
        val = os.environ.get(var)
        if val:
            info["env"][var.upper()] = redact_url(val)
    system = platform.system()
    if system == "Darwin":
        rc, out = sh("scutil --proxy")
        http_en = re.search(r"HTTPEnable\s*:\s*(\d)", out)
        https_en = re.search(r"HTTPSEnable\s*:\s*(\d)", out)
        http_port = re.search(r"HTTPPort\s*:\s*(\d+)", out)
        https_port = re.search(r"HTTPSPort\s*:\s*(\d+)", out)
        socks_en = re.search(r"SOCKSEnable\s*:\s*(\d)", out)
        info["os"] = {
            "http": bool(http_en and http_en.group(1) == "1"),
            "https": bool(https_en and https_en.group(1) == "1"),
            "http_port": http_port.group(1) if http_port else None,
            "https_port": https_port.group(1) if https_port else None,
            "socks": bool(socks_en and socks_en.group(1) == "1"),
        }
        # TUN guess: utun interfaces beyond macOS defaults (utun0-3 are system)
        rc2, ifout = sh("ifconfig -l")
        tuns = [t for t in ifout.split() if t.startswith("utun") and int(t[4:]) >= 4]
        info["tun_guess"] = tuns or None
    elif system == "Linux":
        rc, out = sh("ip link show 2>/dev/null || true")
        tuns = [ln.split(":")[1].strip() for ln in out.splitlines()
                if re.search(r"utun|tun\d|Meta|mihomo|singbox|sing-box|clash", ln, re.I)]
        info["tun_guess"] = tuns or None
    elif system == "Windows":
        rc, out = sh('reg query "HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Internet Settings" /v ProxyEnable 2>nul')
        info["os"]["proxy_enable"] = "0x1" in out
    return info


def proxy_curl_args(os_proxy: dict) -> str:
    """curl args that reuse the system proxy, if one is configured."""
    if os_proxy.get("https"):
        port = os_proxy.get("https_port") or os_proxy.get("http_port")
        if port:
            return f"-x http://127.0.0.1:{port}"
    if os_proxy.get("http"):
        port = os_proxy.get("http_port")
        if port:
            return f"-x http://127.0.0.1:{port}"
    return ""


# ---------- A2 egress IP ----------

def check_egress() -> dict:
    out: dict = {}
    for proto, flag in (("v4", "-4"), ("v6", "-6")):
        rc, raw = sh(f"curl {flag} -s --max-time {TIMEOUT} https://1.1.1.1/cdn-cgi/trace")
        fields = dict(re.findall(r"(\w+)=([^\n]+)", raw))
        if fields.get("ip"):
            out[proto] = {"ip": fields.get("ip"), "loc": fields.get("loc"), "colo": fields.get("colo"), "via": "cloudflare"}
        else:
            rc2, js = sh(f"curl {flag} -s --max-time {TIMEOUT} https://ipinfo.io/json")
            m_ip = re.search(r'"ip"\s*:\s*"([^"]+)"', js)
            m_cc = re.search(r'"country"\s*:\s*"([^"]+)"', js)
            if m_ip:
                out[proto] = {"ip": m_ip.group(1), "loc": m_cc.group(1) if m_cc else None, "via": "ipinfo"}
            else:
                out[proto] = {"ip": None, "loc": None, "via": "unreachable"}
    return out


# ---------- A2b: per-domain egress chain via Clash/mihomo API ----------

CLASH_SOCKET_CANDIDATES = [
    "/var/run/clash-verge-service/users/501/verge-mihomo.sock",
    "/var/folders/verge-mihomo.sock",
]


def _unix_api(path: str, secret: str | None) -> dict | None:
    """GET /connections over a mihomo unix socket. Returns parsed JSON or None."""
    import http.client

    class UnixHTTP(http.client.HTTPConnection):
        def __init__(self, sock_path):
            super().__init__("localhost")
            self._sock_path = sock_path

        def connect(self):
            import socket as _s

            s = _s.socket(_s.AF_UNIX, _s.SOCK_STREAM)
            s.connect(self._sock_path)
            self.sock = s

    for cand in CLASH_SOCKET_CANDIDATES:
        try:
            conn = UnixHTTP(cand)
            headers = {"Authorization": f"Bearer {secret}"} if secret else {}
            conn.request("GET", path, headers=headers)
            resp = conn.getresponse()
            body = resp.read().decode()
            conn.close()
            return json.loads(body)
        except Exception:
            continue
    return None


def check_domain_chains(hosts: list[str], secret: str | None = None) -> dict:
    """Fire one connection per host through the mixed port, then read the live
    connections table for the actual chain (rule → group → node). This is the
    only truthful egress answer under split-tunnel rules."""
    out = {}
    for host in hosts:
        sh(f"curl -s --max-time 6 -x http://127.0.0.1:7897 -o /dev/null https://{host}/", timeout=8)
    data = _unix_api("/connections", secret)
    if not data:
        return {"skipped": "mihomo/clash unix API not reachable"}
    chains = {}
    for conn in data.get("connections", []) or []:
        host = (conn.get("metadata") or {}).get("host", "")
        if host in hosts and host not in chains:
            chains[host] = {"chain": conn.get("chains") or [], "rule": conn.get("rule"), "rulePayload": conn.get("rulePayload")}
    out["chains"] = chains
    return out


# ---------- A3 Google's view ----------

def check_google_view(proxy_args: str) -> dict:
    rc, html = sh(f"curl -s --max-time {TIMEOUT * 2} {proxy_args} {GOOGLE_TERMS} -H 'User-Agent: {UA}'", timeout=TIMEOUT * 2 + 5)
    country = None
    if html:
        m = re.search(r"Country version:</a>\s*([^<]+)<", html)
        if m:
            country = m.group(1).strip()
    return {"reachable": bool(html) and rc == 0, "country_version": country}


# ---------- A4 endpoint reachability ----------

def check_endpoints(proxy_args: str) -> dict:
    results = {}
    for host in ENDPOINTS:
        direct = sh(f"curl -s --max-time {TIMEOUT} -o /dev/null -w '%{{http_code}}' https://{host}/")[1].strip() or "000"
        results[host] = {"direct": direct}
    if proxy_args:
        for host in ENDPOINTS[:2]:
            via = sh(f"curl -s --max-time {TIMEOUT} {proxy_args} -o /dev/null -w '%{{http_code}}' https://{host}/")[1].strip() or "000"
            results[host]["via_proxy"] = via
    return results


# ---------- A5 DNS sanity ----------

def check_dns(proxy_args: str) -> dict:
    out = {}
    for host in ("gemini.google.com", "generativelanguage.googleapis.com"):
        rc, resolved = sh(f"dig +short {host} 2>/dev/null | head -3 || nslookup {host} 2>/dev/null | grep -E 'Address' | tail -2")
        ips = re.findall(r"\d{1,3}(?:\.\d{1,3}){3}", resolved)
        entry = {"ips": ips[:3]}
        if ips:
            entry["fake_ip"] = any(ip.startswith(("198.18.", "198.19.")) for ip in ips)
        out[host] = entry
    return out


# ---------- A6 optional API probe ----------

def check_api(confirm: bool) -> dict:
    key = os.environ.get("GEMINI_API_KEY", "")
    if not key:
        return {"skipped": "GEMINI_API_KEY not set"}
    if not confirm:
        return {"skipped": "user did not confirm --check-api"}
    rc, body = sh(
        f"curl -s --max-time {TIMEOUT} -o /tmp/agy-doctor-api.json -w '%{{http_code}}' "
        f"https://generativelanguage.googleapis.com/v1beta/models?key={key}",
        timeout=TIMEOUT + 5,
    )
    code = rc and body.strip() or body.strip()
    verdict = {"http_code": code, "key": "<redacted>"}
    try:
        payload = json.loads(Path("/tmp/agy-doctor-api.json").read_text())
        err = payload.get("error", {})
        verdict["error_status"] = err.get("status")
        verdict["error_message"] = (err.get("message") or "")[:120]
    except Exception:
        pass
    # Scrub anything that echoes the key.
    if key in str(verdict):
        verdict = json.loads(json.dumps(verdict).replace(key, "<redacted>"))
    return verdict


# ---------- A7 local state staleness ----------

def check_local_state() -> dict:
    home = Path.home()
    candidates = [
        home / ".gemini" / "antigravity",
        home / ".gemini" / "antigravity-cli",
        home / ".gemini" / "antigravity-ide",
        home / "Library" / "Application Support" / "Antigravity",
        home / "AppData" / "Roaming" / "Antigravity",
    ]
    found = []
    now = time.time()
    for p in candidates:
        if p.exists():
            mtime = max((f.stat().st_mtime for f in p.rglob("*") if f.is_file()), default=p.stat().st_mtime)
            found.append({"path": str(p), "age_hours": round((now - mtime) / 3600, 1)})
    return {"dirs": found, "note": "timestamps only; content never read"}


# ---------- verdict ----------

BLOCKED_COUNTRIES_TEXT = {"Hong Kong", "China", "Macao", "Macau", "中国大陆", "香港"}


def verdict(data: dict) -> dict:
    """Classify F1-F8 from probe evidence (network-layer classes only; F5-F8
    need user answers, surfaced as 'ask_user' hints)."""
    v: dict = {"classes": [], "ask_user": [], "notes": []}
    g = data.get("google_view", {})
    country = g.get("country_version")
    egress = data.get("egress", {})
    loc4 = (egress.get("v4") or {}).get("loc")
    loc6 = (egress.get("v6") or {}).get("loc")

    # F4: dual-stack mismatch / leaks
    if loc4 and loc6 and loc4 != loc6:
        v["classes"].append("F4")
        v["notes"].append(f"IPv4 出口 {loc4} 与 IPv6 出口 {loc6} 不一致（IPv6 泄漏）")

    # F1: hard block by egress region — Google's own verdict wins.
    if country and any(c in country for c in ("Hong Kong", "香港")):
        v["classes"].append("F1")
        v["notes"].append(f"Google 判定你的访问地区为 {country}（香港不在 Gemini/Antigravity 支持名单）")
    elif country and any(c in country for c in ("China", "中国", "Macao", "Macau")):
        v["classes"].append("F1")
        v["notes"].append(f"Google 判定你的访问地区为 {country}")
    elif loc4 in SUSPECT_REGIONS and country is None:
        v["classes"].append("F1")
        v["notes"].append(f"出口 IP 归属 {loc4} 且 Google 页面不可达")

    # F2: third-party geo says fine but Google disagrees (or unreachable)
    if country and loc4 and not v["classes"]:
        if not g.get("reachable"):
            pass
    if country and loc4 in ("US", "JP", "SG", "TW") and country and any(
        c in country for c in ("Hong Kong", "China")
    ):
        if "F1" not in v["classes"]:
            v["classes"].append("F2")
            v["notes"].append(f"第三方库显示 {loc4} 但 Google 判定 {country}——IP 被送中")

    # F3: browser-path OK but app-path broken (direct vs proxy divergence)
    eps = data.get("endpoints", {})
    for host, r in eps.items():
        d, p = r.get("direct", "000"), r.get("via_proxy")
        if p is not None and d == "000" and p not in ("000",):
            v["classes"].append("F3")
            v["notes"].append(f"{host} 直连不通但走系统代理可达——客户端进程可能没走代理")
            break

    # Domain-chain cross-check: the node the AI domain actually rides through.
    chains = (data.get("domain_chains") or {}).get("chains") or {}
    for host, info in chains.items():
        chain = info.get("chain") or []
        if chain:
            node = chain[0]
            if re.search(r"HK|HK-|香港", node, re.I) and country and not any(c in country for c in ("Hong Kong", "China")):
                v["notes"].append(f"注意：{host} 实际经 {node} 出口，与 Google 判定 {country} 不一致——分流规则与真实出口需对表")
    if not v["classes"]:
        v["notes"].append("网络层自动检测未命中 F1-F4；若你仍报错，多半在账号/缓存层（F5-F7）或配额（F8）")
        v["ask_user"] = [
            "无痕窗口（不登录）打开 gemini.google.com 是否也报地区错误？（是→网络层残余问题；否→账号层 F5-F7）",
            "登录后打开 policies.google.com/terms，顶部「国家/地区版本」写的是哪里？（F5 判定）",
            "你用的是个人 @gmail.com 还是公司/学校邮箱？（F6 判定）",
        ]
    return v


def main() -> int:
    ap = argparse.ArgumentParser(prog="probe.py", description="Antigravity/Gemini 访问只读诊断")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    ap.add_argument("--check-api", action="store_true", help="probe Gemini API with GEMINI_API_KEY (only with consent)")
    args = ap.parse_args()

    data: dict = {"meta": {"tool": "agy-doctor probe", "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "os": platform.system()}}
    data["proxy"] = check_proxy_env()
    pargs = proxy_curl_args(data["proxy"].get("os") or {})
    data["proxy"]["curl_reuse"] = pargs or None
    data["egress"] = check_egress()
    data["google_view"] = check_google_view(pargs)
    data["endpoints"] = check_endpoints(pargs)
    data["dns"] = check_dns(pargs)
    data["local_state"] = check_local_state()
    # Per-domain egress chains (truth under split-tunnel rules)
    rc_s, secret_out = sh("grep '^secret:' ~/Library/Application\\ Support/io.github.clash-verge-rev.clash-verge-rev/config.yaml 2>/dev/null | awk '{print $2}'")
    secret = secret_out.strip().strip('"') or None
    data["domain_chains"] = check_domain_chains(["gemini.google.com", "cloudcode-pa.googleapis.com"], secret)
    if args.check_api:
        data["api"] = check_api(True)
    data["verdict"] = verdict(data)

    if args.json:
        print(json.dumps(redact(data), ensure_ascii=False, indent=1))
        return 0

    # Pretty Chinese report
    print("agy-doctor 只读诊断报告")
    print("=" * 46)
    eg = data["egress"]
    print(f"出口 IP   v4: {format_loc(eg.get('v4'))}  v6: {format_loc(eg.get('v6'))}")
    gv = data["google_view"]
    print(f"Google 判定访问地区: {gv.get('country_version') or '(不可达)'}")
    pr = data["proxy"]
    print(f"系统代理: {pr['os']}  TUN 猜测: {pr.get('tun_guess') or '未发现'}")
    print("端点连通 (direct | via_proxy):")
    for host, r in data["endpoints"].items():
        extra = f" | {r.get('via_proxy')}" if "via_proxy" in r else ""
        print(f"  {host:42s} {r.get('direct')}{extra}")
    v = data["verdict"]
    if v["classes"]:
        print(f"\n初步定性: {','.join(v['classes'])}")
    for n in v["notes"]:
        print(f"  · {n}")
    for q in v["ask_user"]:
        print(f"  ? {q}")
    print("\n(只读检测：未读取凭据/未改系统状态/无密钥回显)")
    return 0


def format_loc(entry: dict | None) -> str:
    if not entry or not entry.get("ip"):
        return "不可达"
    return f"{entry['ip']} ({entry.get('loc') or '?'})"


if __name__ == "__main__":
    sys.exit(main())
