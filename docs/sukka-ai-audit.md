# Sukka AI 逐项匹配审查

基准：本机运行中的 Mac 主配置，使用 surge-cli rule match 查询候选域名的根域或精确域名；不代表副本已运行。DNS 失败时 FINAL 不能证明正常解析下最终结果。以下是 2026-12-18 的快照；上游变化需重新审查。

| 候选规则 | 当前根域匹配 | 处理 |
| --- | --- | --- |
| `DOMAIN-SUFFIX,g.ai` | `RULE-SET,https://ruleset.skk.moe/List/non_ip/global.conf,Proxy,extended-matching,"update-interval=86400"` | 新增 Gemini |
| `DOMAIN-SUFFIX,x.ai` | `DOMAIN-SUFFIX,x.ai,Claude` | 保留现有优先级；不额外引入 |
| `DOMAIN-SUFFIX,ai.com` | `RULE-SET,https://rawstatic.com/nexitallyy/ProxyRules/main/Extra_AI.list,"AI Suite","update-interval=86400"` | 保留现有优先级；不额外引入 |
| `DOMAIN-SUFFIX,clau.de` | `RULE-SET,https://testingcf.jsdelivr.net/gh/dler-io/Rules@main/Surge/Surge%203/Provider/AI%20Suite.list,"AI Suite",extended-matching,"update-interval=86400"` | 保留现有优先级；不额外引入 |
| `DOMAIN-SUFFIX,dify.ai` | `RULE-SET,https://testingcf.jsdelivr.net/gh/dler-io/Rules@main/Surge/Surge%203/Provider/AI%20Suite.list,"AI Suite",extended-matching,"update-interval=86400"` | 保留现有优先级；不额外引入 |
| `DOMAIN-SUFFIX,meta.ai` | `DOMAIN-SUFFIX,meta.ai,"Meta AI"` | 保留现有优先级；不额外引入 |
| `DOMAIN-SUFFIX,poe.com` | `FINAL,Others,dns-failed` | 新增 AI Suite |
| `DOMAIN-SUFFIX,chat.com` | `RULE-SET,https://testingcf.jsdelivr.net/gh/dler-io/Rules@main/Surge/Surge%203/Provider/AI%20Suite.list,"AI Suite",extended-matching,"update-interval=86400"` | 保留现有优先级；不额外引入 |
| `DOMAIN-SUFFIX,grok.com` | `DOMAIN-SUFFIX,grok.com,Claude` | 保留现有优先级；不额外引入 |
| `DOMAIN-SUFFIX,groq.com` | `RULE-SET,https://testingcf.jsdelivr.net/gh/dler-io/Rules@main/Surge/Surge%203/Provider/AI%20Suite.list,"AI Suite",extended-matching,"update-interval=86400"` | 保留现有优先级；不额外引入 |
| `DOMAIN-SUFFIX,sora.com` | `RULE-SET,https://testingcf.jsdelivr.net/gh/dler-io/Rules@main/Surge/Surge%203/Provider/AI%20Suite.list,"AI Suite",extended-matching,"update-interval=86400"` | 保留现有优先级；不额外引入 |
| `DOMAIN-SUFFIX,claude.ai` | `RULE-SET,https://raw.githubusercontent.com/blackmatrix7/ios_rule_script/master/rule/Surge/Claude/Claude.list,Claude,extended-matching,"update-interval=86400"` | 保留现有优先级；不额外引入 |
| `DOMAIN-SUFFIX,cursor.sh` | `RULE-SET,https://testingcf.jsdelivr.net/gh/dler-io/Rules@main/Surge/Surge%203/Provider/AI%20Suite.list,"AI Suite",extended-matching,"update-interval=86400"` | 保留现有优先级；不额外引入 |
| `DOMAIN-SUFFIX,jasper.ai` | `RULE-SET,https://testingcf.jsdelivr.net/gh/dler-io/Rules@main/Surge/Surge%203/Provider/AI%20Suite.list,"AI Suite",extended-matching,"update-interval=86400"` | 保留现有优先级；不额外引入 |
| `DOMAIN-SUFFIX,claude.com` | `DOMAIN-SUFFIX,claude.com,Claude,extended-matching` | 保留现有优先级；不额外引入 |
| `DOMAIN-SUFFIX,openart.ai` | `RULE-SET,https://testingcf.jsdelivr.net/gh/dler-io/Rules@main/Surge/Surge%203/Provider/AI%20Suite.list,"AI Suite",extended-matching,"update-interval=86400"` | 保留现有优先级；不额外引入 |
| `DOMAIN-SUFFIX,chatgpt.com` | `RULE-SET,https://rawstatic.com/nexitallyy/ProxyRules/main/Extra_AI.list,"AI Suite","update-interval=86400"` | 保留现有优先级；不额外引入 |
| `DOMAIN,claude.site` | `DOMAIN,claude.site,Claude // Added for: claude.site:443` | 保留现有优先级；不额外引入 |
| `DOMAIN-SUFFIX,clipdrop.co` | `RULE-SET,https://testingcf.jsdelivr.net/gh/dler-io/Rules@main/Surge/Surge%203/Provider/AI%20Suite.list,"AI Suite",extended-matching,"update-interval=86400"` | 保留现有优先级；不额外引入 |
| `DOMAIN-SUFFIX,opencode.ai` | `RULE-SET,https://ruleset.skk.moe/List/non_ip/global.conf,Proxy,extended-matching,"update-interval=86400"` | 新增 AI Suite |
| `DOMAIN-SUFFIX,chatgpt.site` | `FINAL,Others,dns-failed` | 新增 AI Suite |
| `DOMAIN-SUFFIX,deepmind.com` | `RULE-SET,https://raw.githubusercontent.com/blackmatrix7/ios_rule_script/master/rule/Surge/Gemini/Gemini.list,Gemini,"update-interval=86400"` | 保留现有优先级；不额外引入 |
| `DOMAIN,ai.google.dev` | `RULE-SET,https://raw.githubusercontent.com/blackmatrix7/ios_rule_script/master/rule/Surge/Gemini/Gemini.list,Gemini,"update-interval=86400"` | 保留现有优先级；不额外引入 |
| `DOMAIN-SUFFIX,anthropic.com` | `RULE-SET,https://raw.githubusercontent.com/blackmatrix7/ios_rule_script/master/rule/Surge/Claude/Claude.list,Claude,extended-matching,"update-interval=86400"` | 保留现有优先级；不额外引入 |
| `DOMAIN,cloud.zed.dev` | `RULE-SET,https://testingcf.jsdelivr.net/gh/dler-io/Rules@main/Surge/Surge%203/Provider/AI%20Suite.list,"AI Suite",extended-matching,"update-interval=86400"` | 保留现有优先级；不额外引入 |
| `DOMAIN-SUFFIX,gemini.google` | `RULE-SET,https://testingcf.jsdelivr.net/gh/dler-io/Rules@main/Surge/Surge%203/Provider/AI%20Suite.list,"AI Suite",extended-matching,"update-interval=86400"` | 保留现有优先级；不额外引入 |
| `DOMAIN-SUFFIX,oaistatic.com` | `RULE-SET,https://rawstatic.com/nexitallyy/ProxyRules/main/Extra_AI.list,"AI Suite","update-interval=86400"` | 保留现有优先级；不额外引入 |
| `DOMAIN,openrouter.ai` | `RULE-SET,https://testingcf.jsdelivr.net/gh/dler-io/Rules@main/Surge/Surge%203/Provider/AI%20Suite.list,"AI Suite",extended-matching,"update-interval=86400"` | 保留现有优先级；不额外引入 |
| `DOMAIN-SUFFIX,perplexity.ai` | `RULE-SET,https://rawstatic.com/nexitallyy/ProxyRules/main/Extra_AI.list,"AI Suite","update-interval=86400"` | 保留现有优先级；不额外引入 |
| `DOMAIN,api.github.com` | `RULE-SET,https://testingcf.jsdelivr.net/gh/dler-io/Rules@main/Surge/Surge%203/Provider/AI%20Suite.list,"AI Suite",extended-matching,"update-interval=86400"` | 保留现有优先级；不额外引入 |
| `DOMAIN-SUFFIX,bard.google.com` | `RULE-SET,https://raw.githubusercontent.com/blackmatrix7/ios_rule_script/master/rule/Surge/Gemini/Gemini.list,Gemini,"update-interval=86400"` | 保留现有优先级；不额外引入 |
| `DOMAIN-SUFFIX,deepmind.google` | `RULE-SET,https://raw.githubusercontent.com/blackmatrix7/ios_rule_script/master/rule/Surge/Gemini/Gemini.list,Gemini,"update-interval=86400"` | 保留现有优先级；不额外引入 |
| `DOMAIN,api.jetbrains.ai` | `RULE-SET,https://testingcf.jsdelivr.net/gh/dler-io/Rules@main/Surge/Surge%203/Provider/AI%20Suite.list,"AI Suite",extended-matching,"update-interval=86400"` | 保留现有优先级；不额外引入 |
| `DOMAIN,jules.google.com` | `RULE-SET,https://testingcf.jsdelivr.net/gh/dler-io/Rules@main/Surge/Surge%203/Provider/AI%20Suite.list,"AI Suite",extended-matching,"update-interval=86400"` | 保留现有优先级；不额外引入 |
| `DOMAIN-SUFFIX,gemini.google.com` | `DOMAIN-SUFFIX,gemini.google.com,Gemini` | 保留现有优先级；不额外引入 |
| `DOMAIN-SUFFIX,notebooklm.google` | `RULE-SET,https://testingcf.jsdelivr.net/gh/dler-io/Rules@main/Surge/Surge%203/Provider/AI%20Suite.list,"AI Suite",extended-matching,"update-interval=86400"` | 保留现有优先级；不额外引入 |
| `DOMAIN,antigravity.google` | `RULE-SET,https://testingcf.jsdelivr.net/gh/dler-io/Rules@main/Surge/Surge%203/Provider/AI%20Suite.list,"AI Suite",extended-matching,"update-interval=86400"` | 保留现有优先级；不额外引入 |
| `DOMAIN,server.codeium.com` | `RULE-SET,https://testingcf.jsdelivr.net/gh/dler-io/Rules@main/Surge/Surge%203/Provider/AI%20Suite.list,"AI Suite",extended-matching,"update-interval=86400"` | 保留现有优先级；不额外引入 |
| `DOMAIN,aida.googleapis.com` | `RULE-SET,https://testingcf.jsdelivr.net/gh/dler-io/Rules@main/Surge/Surge%203/Provider/AI%20Suite.list,"AI Suite",extended-matching,"update-interval=86400"` | 保留现有优先级；不额外引入 |
| `DOMAIN-SUFFIX,aistudio.google.com` | `RULE-SET,https://testingcf.jsdelivr.net/gh/dler-io/Rules@main/Surge/Surge%203/Provider/AI%20Suite.list,"AI Suite",extended-matching,"update-interval=86400"` | 保留现有优先级；不额外引入 |
| `DOMAIN-SUFFIX,generativeai.google` | `RULE-SET,https://raw.githubusercontent.com/blackmatrix7/ios_rule_script/master/rule/Surge/Gemini/Gemini.list,Gemini,"update-interval=86400"` | 保留现有优先级；不额外引入 |
| `DOMAIN,aicode.googleapis.com` | `RULE-SET,https://raw.githubusercontent.com/blackmatrix7/ios_rule_script/master/rule/Surge/Google/Google.list,Google,extended-matching,"update-interval=86400"` | 新增 Gemini（Antigravity） |
| `DOMAIN-SUFFIX,makersuite.google.com` | `RULE-SET,https://raw.githubusercontent.com/blackmatrix7/ios_rule_script/master/rule/Surge/Gemini/Gemini.list,Gemini,"update-interval=86400"` | 保留现有优先级；不额外引入 |
| `DOMAIN-SUFFIX,notebooklm.google.com` | `RULE-SET,https://testingcf.jsdelivr.net/gh/dler-io/Rules@main/Surge/Surge%203/Provider/AI%20Suite.list,"AI Suite",extended-matching,"update-interval=86400"` | 保留现有优先级；不额外引入 |
| `DOMAIN,antigravity-unleash.goog` | `DOMAIN-SUFFIX,antigravity-unleash.goog,Gemini` | 保留现有优先级；不额外引入 |
| `DOMAIN-SUFFIX,geller-pa.googleapis.com` | `RULE-SET,https://testingcf.jsdelivr.net/gh/dler-io/Rules@main/Surge/Surge%203/Provider/AI%20Suite.list,"AI Suite",extended-matching,"update-interval=86400"` | 保留现有优先级；不额外引入 |
| `DOMAIN,gateway.ai.cloudflare.com` | `RULE-SET,https://testingcf.jsdelivr.net/gh/dler-io/Rules@main/Surge/Surge%203/Provider/AI%20Suite.list,"AI Suite",extended-matching,"update-interval=86400"` | 保留现有优先级；不额外引入 |
| `DOMAIN,aisandbox-pa.googleapis.com` | `RULE-SET,https://rawstatic.com/nexitallyy/ProxyRules/main/Extra_AI.list,"AI Suite","update-interval=86400"` | 保留现有优先级；不额外引入 |
| `DOMAIN-SUFFIX,cloudcode-pa.googleapis.com` | `RULE-SET,https://testingcf.jsdelivr.net/gh/dler-io/Rules@main/Surge/Surge%203/Provider/AI%20Suite.list,"AI Suite",extended-matching,"update-interval=86400"` | 保留现有优先级；不额外引入 |
| `DOMAIN,bridge.claudeusercontent.com` | `RULE-SET,https://rawstatic.com/nexitallyy/ProxyRules/main/Extra_AI.list,"AI Suite","update-interval=86400"` | 保留现有优先级；不额外引入 |
| `DOMAIN,server.self-serve.windsurf.com` | `RULE-SET,https://testingcf.jsdelivr.net/gh/dler-io/Rules@main/Surge/Surge%203/Provider/AI%20Suite.list,"AI Suite",extended-matching,"update-interval=86400"` | 保留现有优先级；不额外引入 |
| `DOMAIN,robinfrontend-pa.googleapis.com` | `RULE-SET,https://rawstatic.com/nexitallyy/ProxyRules/main/Extra_AI.list,"AI Suite","update-interval=86400"` | 保留现有优先级；不额外引入 |
| `DOMAIN,alkalicore-pa.clients6.google.com` | `RULE-SET,https://testingcf.jsdelivr.net/gh/dler-io/Rules@main/Surge/Surge%203/Provider/AI%20Suite.list,"AI Suite",extended-matching,"update-interval=86400"` | 保留现有优先级；不额外引入 |
| `DOMAIN,daily-cloudcode-pa.googleapis.com` | `RULE-SET,https://testingcf.jsdelivr.net/gh/dler-io/Rules@main/Surge/Surge%203/Provider/AI%20Suite.list,"AI Suite",extended-matching,"update-interval=86400"` | 保留现有优先级；不额外引入 |
| `DOMAIN-SUFFIX,generativelanguage.googleapis.com` | `RULE-SET,https://raw.githubusercontent.com/blackmatrix7/ios_rule_script/master/rule/Surge/Gemini/Gemini.list,Gemini,"update-interval=86400"` | 保留现有优先级；不额外引入 |
| `DOMAIN-SUFFIX,proactivebackend-pa.googleapis.com` | `RULE-SET,https://raw.githubusercontent.com/blackmatrix7/ios_rule_script/master/rule/Surge/Gemini/Gemini.list,Gemini,"update-interval=86400"` | 保留现有优先级；不额外引入 |
| `DOMAIN,daily-cloudcode-pa.sandbox.googleapis.com` | `RULE-SET,https://testingcf.jsdelivr.net/gh/dler-io/Rules@main/Surge/Surge%203/Provider/AI%20Suite.list,"AI Suite",extended-matching,"update-interval=86400"` | 已补入 `curated/gemini.list`（Gemini 专属端点） |
| `DOMAIN-KEYWORD,alkalimakersuite-pa.clients6.google.com` | `未查询（特殊匹配）` | 不引入：关键字规则范围不明确 |
| `DOMAIN-KEYWORD,openai` | `未查询（特殊匹配）` | 不引入：过宽，可匹配无关域名 |
| `URL-REGEX,https://www\.google\.com/.*continue=https://gemini\.google\.com.+` | `未查询（特殊匹配）` | 已在 Mac 副本停用注释：`[MITM]` 不含 `www.google.com`，HTTPS 请求无可见 URL，永不匹配（不开启 `www.google.com` MITM） |

## Voice IP
按 CIDR 聚合（`ipaddress.collapse_addresses`）核对：OpenAI 官方 voice JSON 快照含 859 个 `/32`，与 Sukka `List/ip/ai.conf` 的 853 个去重 IP 前缀在地址集合层面 **100% 精确等价（零差异）**——Sukka 中的 6 个 `/31`（`134.138.50.120/31`、`172.128.34.220/31`、`172.128.34.224/31`、`74.152.64.2/31`、`9.205.248.20/31`、`9.205.94.184/31`）恰好等价于 OpenAI 官方的 12 个 `/32`（此前旧版 `update.py` 误用网络对象精确相等对比，漏掉了这 6 个 `/31`）。已修复 `update.py` 先聚合官方前缀再以 `subnet_of` 判定，全部 853 条 IP 前缀均通过交集验证纳入 `rules/openai-voice-ip.list`。Sukka 中的 `IP-ASN,399358` 归属 Anthropic（已在 `rules/claude-ip.list` 单独绑定 Claude），不包含在 Voice IP 交集中。两份数据按每日更新重新校验交集。

本列表仅评估候选条目，不代表所有规则之间的完整覆盖证明。
