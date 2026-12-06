# linux.do 首发帖草稿（发布前需 Harold 过目点头）

**标题**：别急着买新号：写了个只读诊断 Skill，30 秒分清 Antigravity/Gemini 是节点送中、TUN 漏代理还是账号锁区

**板块**：前沿快讯 / 资源杂谈（按版规选）

---

## 正文

先说一个反常识的发现：**很多人以为「ipinfo 显示美国 = 节点没问题 = 报错就是被封号」，这条推理链有两处都是错的。**

1. **Google 用的是自家 GeoIP 库**，跟 ipinfo/ip2location 不同步。我实测（Clash Verge 切 HK/US 双出口）：US 出口下匿名打开 policies.google.com/terms，页面「国家/地区版本」显示 United States；切到 HK 出口，同一个页面立刻变成 Hong Kong。这个字段是 Google 服务器侧判定的访问地区，比任何第三方库都硬。
2. **分流规则会骗人**。切到 HK 节点后，用 1.1.1.1 的 trace 查出口还是显示 US——因为 AI 组只接管 gemini/googleapis 域名，trace 走的是默认规则组。你测的出口和你 AI 流量实际走的出口可能根本不是同一个节点。

所以社区里大量「换了好几个号还是不行」的案例，问题往往根本不在号上：

| 症状 | 真实原因 | 该做什么 |
|---|---|---|
| 网页红条 not supported | 出口在受限区（**香港不在名单内**） | 换 JP/US/SG/TW |
| ipinfo=US 却还是报错 | Google 内部库把你节点段判成受限区（送中） | 换非广播段节点 |
| 浏览器能开 App 转圈 | 代理只管了浏览器，Antigravity 进程漏网 | 开 TUN |
| 时好时坏、某些 WiFi 才挂 | IPv6 绕过代理直连 | 代理接管 v6 |
| 无痕能开，登录就挂 | **账号归属地锁定，换节点没用** | 看官方表单/换号 |
| 429 RESOURCE_EXHAUSTED | 配额限流，跟封号无关 | **别买号别换节点** |

## 我做了什么

把这些整理成一个开源诊断工具 **agy-doctor**（GitHub: Jackzigen/agy-doctor）：

- **纯 Python 3 标准库**，零依赖，单文件 `probe.py`，约 10 秒跑完
- 严格只读：不读凭据、不改系统、不回显密钥（API 探测要你显式加 `--check-api`）
- 自动检测：出口 IP（v4/v6 分开）、Google 判定地区、Antigravity 关键端点「直连 vs 走代理」对比、DNS/Fake-IP、还能直读 Clash/mihomo 的连接表看 **AI 域名实际走的节点链**
- 网络层全绿但你还是报错？它会转入账号层问询（无痕二分法 → Country Version → 账号类型），分清「锁区 / Workspace 限制 / 本地缓存污染」
- 也做成了 Agent Skill：装进 Claude Code / Antigravity 里直接说「帮我看看为啥登不上」，Agent 按流程诊断输出中文报告卡
- Antigravity 自己连不上也能用——直接命令行跑 `python3 scripts/probe.py`，不依赖任何 Agent

## 边界（先说清楚）

只做诊断：查网络路径、清客户端缓存建议、核对官方公开的账号地区状态。**不提供买号渠道、养号技巧、伪造地址账单或任何违反 Google ToS 的方法**。归属地确实锁定的，官方路径只有真实移居后的 country-association-form。

## 验证情况

判定逻辑全部来自真机取证：macOS + Clash Verge，HK/US 双出口切换，terms 国别字段随出口精确翻转；F1 判定在真实 HK 出口下验证命中；11 个单测覆盖分类与脱敏。

---

- 仓库：https://github.com/Jackzigen/agy-doctor （双语 README，MIT）
- 一行自检：`python3 probe.py`（或 `--json` 给 Agent）

欢迎贴你卡住时的 `probe.py --json` 输出（记得自查看一眼有没有敏感信息，脚本本身会脱敏 key），真实的奇怪案例会继续补进分类树。

## 发布 checklist（发布前逐项过）

- [ ] Harold 过目正文（尤其「边界」段）
- [ ] GitHub 仓 README 里加 linux.do 互链？——先不加，避免版规判导流
- [ ] 选板块与时段（工作日晚上 8-10 点流量最好）
- [ ] 准备 1-2 张终端报告截图（就用本机 US 出口的真实输出）
- [ ] 发帖后 2 小时内盯回复，收集异常样本进 v0.1.1
