"""probe.py unit tests: F1-F8 mock classification + redaction. No network."""
import importlib.util
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import probe  # noqa: E402


def mk(egress=None, google=None, endpoints=None, dns=None, proxy=None):
    return {
        "egress": egress or {},
        "google_view": google or {},
        "endpoints": endpoints or {},
        "dns": dns or {},
        "proxy": proxy or {},
    }


# ---------- F1: Google-side region verdict is the golden signal ----------

def test_f1_hk_google_verdict():
    d = mk(
        egress={"v4": {"ip": "1.2.3.4", "loc": "HK"}, "v6": {"ip": None, "loc": None}},
        google={"reachable": True, "country_version": "Hong Kong"},
    )
    v = probe.verdict(d)
    assert "F1" in v["classes"]


def test_f1_cn_google_verdict():
    d = mk(egress={"v4": {"ip": "1.2.3.4", "loc": "HK"}}, google={"reachable": True, "country_version": "China"})
    assert "F1" in probe.verdict(d)["classes"]


# ---------- F2: third-party says US but Google says HK ----------

def test_f2_ip_sent_to_cn():
    d = mk(
        egress={"v4": {"ip": "9.9.9.9", "loc": "US"}, "v6": None},
        google={"reachable": True, "country_version": "Hong Kong"},
    )
    v = probe.verdict(d)
    assert "F2" in v["classes"] or "F1" in v["classes"]


# ---------- F3: direct fails but proxy works ----------

def test_f3_app_path_broken():
    d = mk(
        egress={"v4": {"ip": "9.9.9.9", "loc": "US"}},
        google={"reachable": True, "country_version": "United States"},
        endpoints={"cloudcode-pa.googleapis.com": {"direct": "000", "via_proxy": "404"}},
    )
    assert "F3" in probe.verdict(d)["classes"]


# ---------- F4: dual-stack mismatch ----------

def test_f4_ipv6_leak():
    d = mk(
        egress={"v4": {"ip": "1.1.1.1", "loc": "US"}, "v6": {"ip": "::2", "loc": "CN"}},
        google={"reachable": True, "country_version": "United States"},
    )
    assert "F4" in probe.verdict(d)["classes"]


# ---------- clean network → ask_user (F5-F8 need answers) ----------

def test_clean_network_asks_user():
    d = mk(
        egress={"v4": {"ip": "9.9.9.9", "loc": "US"}, "v6": {"ip": "9.9.9.9", "loc": "US"}},
        google={"reachable": True, "country_version": "United States"},
        endpoints={"cloudcode-pa.googleapis.com": {"direct": "404"}},
    )
    v = probe.verdict(d)
    assert v["classes"] == []
    assert v["ask_user"], "must surface account-layer questions"
    assert any("无痕" in q for q in v["ask_user"])


# ---------- redaction ----------

def test_redact_key_values():
    data = {"api_key": "AIzaSyD-1234567890abcdefghijk", "nested": {"token": "abc", "note": "safe"}}
    out = probe.redact(data)
    assert out["api_key"] == "<redacted>"
    assert out["nested"]["token"] == "<redacted>"
    assert out["nested"]["note"] == "safe"


def test_redact_url_credentials():
    assert probe.redact_url("http://user:pass@127.0.0.1:7897") == "http://***@127.0.0.1:7897"


def test_redact_aiza_strings_anywhere():
    out = probe.redact("see AIzaSyD-1234567890abcdefghijk inline")
    assert "AIzaSyD-1234567890abcdefghijk" not in out


# ---------- verdict JSON contract ----------

def test_verdict_shape():
    v = probe.verdict(mk(google={"reachable": True, "country_version": "Hong Kong"}))
    assert {"classes", "ask_user", "notes"} <= set(v)
    assert isinstance(v["classes"], list) and isinstance(v["notes"], list)


# ---------- probe CLI end-to-end (mock network by monkeypatching sh) ----------

def test_probe_main_json_redacts(monkeypatch, capsys, tmp_path):
    fake = {
        "proxy": {"os": {}, "env": {}},
        "egress": {"v4": {"ip": "9.9.9.9", "loc": "US"}, "v6": {"ip": None, "loc": None}},
        "google_view": {"reachable": True, "country_version": "United States"},
        "endpoints": {"generativelanguage.googleapis.com": {"direct": "404"}},
        "dns": {},
        "local_state": {"dirs": []},
    }
    mapping = {"check_proxy_env": "proxy", "check_egress": "egress", "check_google_view": "google_view",
               "check_endpoints": "endpoints", "check_dns": "dns", "check_local_state": "local_state"}
    for fn, key in mapping.items():
        monkeypatch.setattr(probe, fn, lambda *a, _k=key, **k: fake.get(_k, {}))
    monkeypatch.setattr(sys, "argv", ["probe.py", "--json"])
    rc = probe.main()
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert "verdict" in payload
