# agy-doctor

**30 秒查清 Antigravity / Gemini 到底是哪一层拦了你 —— 花钱买新号之前先看这里。**

[English](README.md)

`agy-doctor` 是一个 Agent Skill + 只读探测脚本。它帮你分清 8 类互相独立的故障：出口节点在受限地区、IP 被 Google 误判（「送中」）、代理漏了客户端进程、IPv6 泄漏、账号锁区、配额限流……每一类的修法完全不同，而且只有一类需要动账号。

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

## 为什么

linux.do / V2EX 上最常见的误区：把「节点送中」「代理漏了 App」「429 限流」统统当成「账号被封」，然后花钱买新号——买完发现照样报错。`agy-doctor` 用证据代替猜测：

- 查 **Google 自己判定的访问地区**（policies.google.com/terms 的「国家/地区版本」），而不是第三方 IP 库——两者经常不同步，这正是「ipinfo 显示美国却提示地区不支持」的真相
- 逐端点对比「直连 vs 走代理」，抓出浏览器能用但 App 转圈的分流漏网
- 网络全绿时自动转入账号层问询（无痕测试 / Country Version / 账号类型），一步锁定 F5/F6/F7

## 8 类故障速查

| # | 故障 | 黄金信号 | 一句话修法 |
|---|---|---|---|
| F1 | 出口地区硬拦截 | Google 判定 Hong Kong/China | 换 JP/US/SG/TW 节点 |
| F2 | IP 送中（内部 GeoIP 不同步） | ipinfo=US 但 Google=HK | 换非广播段节点 |
| F3 | 代理漏客户端进程 | 端点直连 000、走代理可达 | 开 TUN |
| F4 | IPv6/DNS 泄漏 | v4/v6 出口国不一致 | 代理接管 v6 / 关本地 v6 |
| F5 | 账号归属地锁定 | 网络绿+无痕正常+登录才挂 | 官方表单/合规账号，换节点**无用** |
| F6 | Workspace/年龄受限 | 非个人 gmail 或年龄未验 | 换个人号/找管理员 |
| F7 | 本地缓存污染 | 换过脏节点后一直转圈 | 清缓存+撤授权重登 |
| F8 | 配额限流 | 429 RESOURCE_EXHAUSTED | **别买号别换节点**，等刷新 |

## 使用

**独立运行**（不需要任何 Agent——Antigravity 自己连不上时照样能查）：

```bash
python3 scripts/probe.py            # 中文体检报告
python3 scripts/probe.py --json     # 结构化输出，喂给任意 Agent
```

**作为 Agent Skill**：把本仓库软链到 `~/.claude/skills/agy-doctor`（或 Antigravity / Hermes 的技能目录），然后直接说「Antigravity 登录转圈帮我看看」——Agent 会按 7 步流程走完诊断并输出中文报告卡。

零依赖：纯 Python 3 标准库，macOS / Linux / Windows 通用。

## 边界（先读再问）

严格只读：不读凭据、不改系统状态、输出绝不回显密钥、API 探测仅在用户明确同意时进行。我们只帮**网络路径、客户端缓存、官方公开的账号地区状态**排查——不提供买号、养号、伪造地区材料或任何违反 Google ToS 的手段。完整红线见 [references/tos-boundary.md](references/tos-boundary.md)。

## 验证方法

macOS + Clash Verge 真机取证：HK/US 双出口切换实测——匿名 Google Terms 页的「国家/地区版本」随出口精确翻转（US ↔ Hong Kong）；受限地区下匿名 gemini.google.com 依然可达（拒绝发生在登录后）；直连 vs 代理端点对比可暴露分流漏网。11 个单测覆盖 F1-F4 分类与密钥脱敏，F1 判定经真实 HK 出口验证。

MIT
