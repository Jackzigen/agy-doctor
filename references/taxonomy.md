# F1-F8 故障判定树（含实锤边界）

> 判定顺序：从外到内、先无状态后登录态。网络层 F1→F4 用 probe 自动判；账号层 F5→F7 靠问询；F8 靠错误码。
> 以下判定特征全部来自 2026-12 真机取证（Clash Verge + HK/US 双出口实测），非猜测。

## F1 出口地区硬拦截

- **黄金信号**：匿名访问 `policies.google.com/terms`，页面中 `Country version:</a> <国名>`。
  - 实测：US 出口 → `United States`；HK 出口 → `Hong Kong`。这是 Google 服务器侧的判定，比任何第三方 IP 库都硬。
- **受支持地区**（截至 2026-12）：US、JP、SG、TW、EU 多数国家等；**HK/CN/MO 不在 Gemini/Antigravity 名单**。
- 边界：`Country version` 与出口 IP 所在国偶有出入（Google 风控加权）——以 terms 页为准。

## F2 IP 送中（Google 内部 GeoIP 与第三方库不同步）

- 症状：ipinfo 显示 US/JP，但 terms 判 HK/CN；或「昨天行今天不行」。
- 判定：`egress.loc ∈ 支持区` **且** `google_view.country_version ∈ 不支持区` → F2。
- 高危段：广播 IP、共享机场热门段、大厂云（阿里/AWS 大众段复用率高）。本机样本：阿里云 US（AS45102）在 US 出口下正常，但同段被滥用后可能被降级。

## F3 代理覆盖不全 / 进程分流漏网

- 判定：任一关键端点 `direct=000 且 via_proxy=可达` → F3。
- 实测认知：`gemini.google.com` 直连 000（断）而 `googleapis.com` 直连 404（通）——**直连可达性不是健康判据**，必须分端点对比。
- 典型场景：浏览器走插件代理 OK；Antigravity 桌面进程/后台组件（`cloudcode-pa.googleapis.com`）直连 → 转圈。

## F4 IPv6 / DNS 泄漏

- v4/v6 出口国不一致 → F4。Fake-IP 段（198.18.0.0/15）属正常（代理接管），不是泄漏。
- DNS 解析到明显污染 IP 或本地 ISP 边缘 → 提示开远程 DNS/Fake-IP。

## F5 账号归属地锁定（换节点无用！）

- 判定链：网络全绿 + 无痕正常 + 登录才报错 + 登录态 terms「国家/地区版本」= 不支持区 → F5。
- 实锤纠偏：**+86 手机号本身通常不单独致死**；决定性的是账号法律归属地（Country Version）与历史 Play/支付国家叠加。
- 诚实修复：只能官方 [country-association-form](https://policies.google.com/country-association-form)（真实移居）或换归属地合规的账号。**工具不提供任何伪造手段**。

## F6 Workspace / 资质受限

- 非个人 `@gmail.com`（公司/学校域名）且管理员未开服务；或 18+ 年龄未验证。网络与账号地区都正常。

## F7 客户端本地状态污染

- 症状：用错节点（HK）登过一次 → 换干净节点仍转圈/弹回登录。
- 判定：网络全绿 + 浏览器登录 OK + 本地 `~/.gemini/antigravity*` 修改时间早于切节点时间。
- 修复：退出进程 → 备份后清缓存与系统凭据 → myaccount.google.com/connections 撤授权 → 干净环境重登。

## F8 配额 / 限流 / 抖动（与封号无关！）

- `429 RESOURCE_EXHAUSTED` / 503 / 超时 → F8。安抚：别买号别换节点。
- API 探测（仅用户同意 + key 存在时）：200=通；400 FAILED_PRECONDITION=地区类（回 F1/F2）；429=配额；401/403=key 无效。
