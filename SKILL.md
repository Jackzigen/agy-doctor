---
name: agy-doctor
description: Antigravity/Gemini 国内访问诊断——用户报「not supported in your region」、登录转圈、API FAILED_PRECONDITION、429 时触发。只读体检 + F1-F8 分型 + 中文报告。触发词：Antigravity 不能用、Gemini 地区错误、region not supported、送中、IP 被判香港、诊断、agy-doctor
---

# agy-doctor — Antigravity/Gemini 访问诊断

帮用户 30 秒分清「节点送中 / 代理漏进程 / IPv6 泄漏 / 账号锁区 / 配额限流」，避免花冤枉钱买新号。

## 硬红线（先读这个）

只帮用户排查**本地网络路径、客户端缓存、官方公开的账号地区状态**。
❌ 绝不提供：买号渠道、养号技巧、伪造居住地址/账单、绕过年龄或组织策略。
用户问这些 → 用 references/tos-boundary.md 的标准话术拒答。

## 诊断流程（7 步，命中即提前收敛）

1. **收集症状**：哪里卡（App/网页/API）？报错原话？「网页行但 App 不行」还是「全挂」？含 `429/quota` → 直接跳 F8。
2. **征得同意后跑**：`python3 scripts/probe.py --json`（只读，10 秒，无密钥回显）。
3. **网络层判定**（按 verdict.classes）：
   - `F1` Google 判定访问地区为 HK/CN/MO → 出口在被支持名单外
   - `F2` 第三方库说 US 但 Google 判 HK → IP 送中（Google 内部 GeoIP 不同步）
   - `F3` 端点直连不通但走代理可达 → 客户端进程没走代理（开 TUN）
   - `F4` v4/v6 出口国家不一致 → IPv6 泄漏
4. **网络全绿但用户仍报错** → 黄金二分题：「无痕窗口（不登录）开 gemini.google.com 报不报错？」
   - 无痕也挂 → 网络层残余（补查浏览器代理/WebRTC）
   - 无痕正常、登录才挂 → 账号/缓存层
5. **账号层追问**：登录态开 policies.google.com/terms 看「国家/地区版本」（F5）；个人 @gmail.com 还是 Workspace/学校邮箱（F6）；最近切过节点、之前用 HK 登过一次（F7）。
6. **输出中文报告卡**：一句话结论 + 实测证据表（✅/⚠️/❌）+ 已排除的误区（「别买新号」）+ ≤5 步修复清单。
7. **修复后复测**：重跑 probe.py 确认标红项转绿。

详细判定树与边界：references/taxonomy.md；分平台修复步骤：references/fix-playbook.md。

## 报告模板（必须用）

```
【结论】你的账号大概率没问题，问题在 F2：IP 被 Google 误判为受限地区（IP 送中）。
【证据】ipinfo=US ✅ | Google terms=Hong Kong ❌ | cloudcode 端点直连通 ✅
【已排除】不是配额耗尽（无 429）、不是 IPv6 泄漏（v4/v6 一致）——先别买新号！
【修复】1) 换非广播段节点 2) 重启 Antigravity 3) 重跑 probe 确认 terms 变 US
```

## 探测脚本的边界（诚实告知用户）

- 能测：出口 IP/地区（Google 视角为准）、端点连通、DNS/Fake-IP、本地状态时间戳
- 不能测：账号内部风控分、浏览器 WebRTC 泄漏（给检测页让用户自测）、用户私有分流规则树
- 匿名 gemini 可达 ≠ 能用：地区拒绝发生在登录后的账号校验（F1 vs F5 边界，实测实锤）
