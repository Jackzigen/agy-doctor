# 修复手册（分平台，诚实直给）

## F1 出口硬拦截 → 换节点

| 平台 | 动作 |
|---|---|
| Clash Verge / Mihomo | 切换到 JP/US/SG/TW 节点；确认规则里 `googleapis.com`、`gemini.google.com`、`antigravity.google` 走代理组 |
| Surge | 同上；确认策略组未含 HK 兜底 |
| 任何 | **换完重启 Antigravity**（客户端有连接缓存） |

误区：「香港节点能开 YouTube 所以能用 Gemini」→ 错，HK 不在名单。

## F2 IP 送中 → 换干净的段

- 换非广播、低复用节点（小众原生段/合规云冷门区）。
- 重启客户端 + 重跑 probe 确认 terms 变为支持区。
- 误区：「ipinfo=US 就不是节点问题」→ Google 用自家 GeoIP，不同步很常见。

## F3 进程漏代理 → TUN 或显式代理

- 首选：代理工具开 **TUN 模式**（虚拟网卡全局接管）。
- 备选：给终端导出 `HTTPS_PROXY=http://127.0.0.1:<混合端口>`；注意是 **http 代理协议**（Clash mixed 端口实测），不是 socks5也不是 https-proxy 协议。
- 确认规则包含 `googleapis.com`、`google.com`、`antigravity.google`、`gstatic.com`。
- 误区：「Chrome 装了 SwitchyOmega = 全局代理」→ 只管浏览器。

## F4 IPv6/DNS 泄漏

- 代理侧：开启 IPv6 接管或 Fake-IP/远程 DNS。
- 系统侧：关本地 IPv6（macOS 网络设置 / Linux sysctl）。

## F5 账号锁区（换节点没用，诚实告知）

1. 登录态开 `policies.google.com/terms` 看「国家/地区版本」；`pay.google.com` 看支付国家。
2. 真实移居 → 官方 country-association-form；否则换归属地合规的账号。
3. 本工具不提供伪造地址/账单等任何绕过手段。

## F6 Workspace/年龄

- 换个人 @gmail.com，或联系管理员在 Admin Console 开服务；年龄在账号个人信息核验。

## F7 缓存污染

1. 完全退出 Antigravity（含后台进程）。
2. 备份后清理：macOS `~/.gemini/antigravity*`、`~/Library/Application Support/Antigravity`；Windows `%USERPROFILE%\.gemini\` + 凭据管理器里的 antigravity/gemini 项。
3. `myaccount.google.com/connections` 撤销旧授权。
4. TUN 开启、probe 全绿后重登。

## F8 配额

- 核对错误码 429 → 等刷新窗口或换低耗模型；查 status.google.com 确认非全球故障。
- 别买新号、别重装系统。
