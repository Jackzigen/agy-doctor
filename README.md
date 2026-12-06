# agy-doctor

**30-second diagnosis for Antigravity / Gemini access failures — before you waste money on a new account.**

[中文文档](README.zh-CN.md)

`agy-doctor` is an agent skill + read-only probe script that pins down **which layer** is blocking your Google AI access: the proxy exit region, a mis-judged IP ("sent to CN"), a leaky process proxy, IPv6 leaks, account region locks, or simple quota exhaustion. Each has a different fix — and only one of them means your account is the problem.

```console
$ python3 scripts/probe.py
agy-doctor 只读诊断报告
==============================================
出口 IP   v4: 47.88.54.200 (US)  v6: (same)
Google 判定访问地区: United States
端点连通 (direct | via_proxy):
  generativelanguage.googleapis.com          404 | 404
  cloudcode-pa.googleapis.com                404 | 404
  · 网络层自动检测未命中 F1-F4；若你仍报错，多半在账号/缓存层（F5-F7）或配额（F8）
```

## Why

Community forums (linux.do, V2EX) are full of users conflating "blocked exit node" with "account banned" with "quota exhausted" — and buying new accounts when their existing one is fine. `agy-doctor` replaces guesswork with evidence: it checks **Google's own view of your region** (not third-party IP databases, which frequently disagree), probes the exact endpoints Antigravity uses, and interviews you for the account-layer questions no script can answer.

## The 8 failure classes

| # | Class | Golden signal |
|---|---|---|
| F1 | Exit region hard-blocked | Google terms page says Hong Kong/China |
| F2 | IP mis-judged by Google's internal GeoIP | ipinfo says US, Google says HK |
| F3 | Proxy misses the app process | endpoint direct=000 but via-proxy OK |
| F4 | IPv6/DNS leak | v4/v6 egress countries differ |
| F5 | Account region lock (changing nodes won't help) | clean network + incognito OK + login fails |
| F6 | Workspace/age restriction | non-gmail account, admin hasn't enabled |
| F7 | Stale client cache/OAuth loop | switched from a bad node, still spinning |
| F8 | Quota/limit (not a ban!) | 429 RESOURCE_EXHAUSTED |

## Use

**Standalone** (no agent needed — Antigravity itself may be down, that's the point):

```bash
python3 scripts/probe.py            # Chinese human-readable report
python3 scripts/probe.py --json     # feed to any agent
```

**As an agent skill**: symlink this repo into your agent's skills directory (`~/.claude/skills/agy-doctor`, Antigravity skills, Hermes skills), then just describe your problem — "Antigravity 登录转圈" — and the agent runs the flow for you.

## Boundaries (read before asking)

Read-only: no credential access, no system changes, no key echo in output, opt-in API probe only. We help with **network paths, client caches, and official account-region status** — we do not provide account purchasing, farming, region-forgery, or any ToS-violating technique. See [references/tos-boundary.md](references/tos-boundary.md).

## How it was validated

Real-machine forensics on macOS with Clash Verge switching between HK and US exits: the `Country version` field on the anonymous Google Terms page flips between `United States` and `Hong Kong` exactly with the exit region, anonymous gemini.google.com stays reachable from blocked regions (the rejection happens post-login), and direct-vs-proxy endpoint probes expose split-tunneling gaps. 11 unit tests cover classification and secret-redaction; the F1 verdict is verified against a real HK exit.

MIT
