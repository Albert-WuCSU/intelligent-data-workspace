> **当前产品约束（2026-11-06，D086）：自然语言首问，无预选口径/来源；Agent探索与澄清后自主选源，右栏只投影实际来源/任务附件/产物。聊天附件与统一临时表、RAG兼容端口为规划，尚未实现。详见 `project-control/modules/M04/QUESTION_FIRST_ATTACHMENTS_PLAN.md`。旧手选来源要求已被覆盖，不删除历史验收证据。

# M04-B PLAN｜Claude Agent SDK＋Skills＋治理 Harness
2026-11-03 · M04-C02-SDK · 主线方向变更 D-M04B-CLAUDE-SDK-070 · 当前 DO / not_verified

## 1. 用户任务与选择理由
业务用户可能只知道经营问题，不知道数据/口径/表名。通过连续对话理解意图、按需读取Skills并探索授权元数据，补齐关键口径后取数，不要求先选metric_id或把思考拆成审批步骤。模型选择路线；真正执行仍有必要的人类确认。保留已验收黑白主题、历史、左设置/知识库、右来源摘要、真实pipeline和结构卡，SQL/Schema/工具日志折叠。用户选择SDK以获得更灵活工具编排，这是设计假设，不宣称Claude比LangGraph更准确。

## 2. 已批准与本轮边界
用户明确决定Claude SDK主线，更新规划/Skill/PRD/更新日志并上传GitHub，LangGraph另留分支。保留M04原ID、M01/M02/M04-A/M03验收、预算D053与PG/生产后补，旧方向D058/D069原记录不删，D070替代编排方向，不撤销历史安装许可。
D071已批准固定SHA wheel项目venv离线安装＋离线/合成fixture S02，不含真实模型收费、生产SQL、新模型端点、结果行外发、WSL/container安装、部署或push。版本锁和安装已完成；真实SDK网关与生产仍按后续独立门禁，已选SDK方向不再重复询问。

## 3. 目标架构（不是已实现）
业务问题→产品Skill选择/加载→模型澄清与授权元数据探索→指标优先或SQL申请→治理工具检查授权/版本/预算/确认→MCP真实执行→自动质量检查→回执校验→结果发布/解释/下一步。
- Claude Agent SDK承担模型/tool_use循环；产品Skills是任务知识，不是project-pdca，也不继承当前助手Skill/MCP/Bash/凭证。
- 产品托管版本化Skills候选：问题理解/取数路由、指标查询、SQL查询、质量解释；QA执行是后端必经步骤，不靠模型记得调用QA Skill。
- 模型可自行选择检索/澄清顺序；代码不规定全部推理路径，仅守危险动作和输出证据。未知诉求先探索，不反复问已明确槽位。
- 最小工具候选：load_skill/resolve_route、search_semantics、read_authorized_metadata、propose_metric_query、propose_sql_query、request_confirmation、execute_approved_query、get_receipt、publish_result。名称是项目合同候选，非保证SDK原生同名接口；优先受治理MCP适配，模型不传tenant/路径/任意权限。
- 执行请求绑定已加载Skill/version与RouteTrace（指标匹配/SQL理由）、语义/来源/schema/model/plan hash。RouteTrace可审计但不证明内部推理或绝对最佳选型；无证据/版本失效拒绝，缺口径澄清。
- 匹配已批准指标则确定性指标引擎；复杂SQL仍服务端AST/方言/真实字段/扫描预算/只读权限，JOIN需M03明确关系/keys/cardinality/grain和独立批准，不根据同名字段猜。拒绝不换账号/源/引擎绕路。
- 取数工具内部执行QA，发布入口核QueryReceipt＋QualityReceipt＋当前owner/版本。质量FAIL/超限/UNKNOWN不能包装验证通过；空集、WARN、部分结果明确限制与修复建议。没有下载资产不造按钮。

## 4. SDK安全与适配核验（迁移阻断条件）
S01已完成公开release、官方文档与固定wheel只读核验：候选为Python SDK 0.2.177＋捆绑CLI 2.1.317；Windows wheel SHA256=7997db488354a539c08b5b6b16717d99ae67903ae7351da43d51b68b80097fad，离线dry-run仅新增SDK且无旧包替换。安装/CLI执行/真实网关仍not_run。完整法律、隔离、预算与工具合同见[SDK_S01_INSTALL_PLAN.md](SDK_S01_INSTALL_PLAN.md)。
1. 已核确切SDK＋内置CLI版本/哈希/包大小/依赖/Python3.12-Windows wheel及许可/CommercialTerms；安装与部署分发仍按独立批准，不把SDK包的MIT标记覆盖到所有运行条款。
2. 官方不支持通过网关路由Claude Code到非Claude模型；现有AIPlan/DeepSeek文本与固定流式成功不属于受支持SDK路径。须先确认授权Claude模型与对应base URL/auth，再实测Messages/tool_use/Skill/stream/usage；不得自动换模型、端点或供应商。
3. 独立runner进程最小环境、独立cwd/config/HOME/temp和资源限额。SDK env={}不阻断继承，禁宿主Claude/Codex登录/keys/user settings/hooks/plugin自动加载。原生Windows实测宿主全局CLAUDE.md可泄漏后，改为setting_sources=[]＋仅含受控Skill/清单的本地plugin，精确加载governed:data-query；不给任意文件Read权限，禁未知MCP/hooks。
4. 明确tools暴露/disallowed工具/权限回调/hooks优先级，禁bypassPermissions；不靠allowed_tools或hook保证工具安全。执行/发布工具的后端鉴权是最终门禁。Bash/Write/任意Read/WebFetch/子Agent等默认不暴露；后续代码分析按明确沙箱新方案，不为灵活性放开主机。
5. 关闭不必要遥测/外部trace/缓存外发，核SDK启动/退出和进程树/WindowsJob；挂起确认不能占无限runner。真实状态事件映射现有任务卡，不显示模型思考链/Key。

## 5. 预算、恢复与复用
D053整体campaign不重置。旧一次generate/128输出token/2000输入字符路径是LangGraph首切片上限，不能直接扩成SDK多轮工具预算；需形成每任务turn/tool/token/墙钟与费用预留子合同，SDK max_budget_usd不是第三方网关实际账单硬保证。未知收费保留预留、不静默repair/fallback，新付费测试用户明确进行。
复用既有MCP/Worker/SQLAST/semantic/version/receipt/QA逻辑，迁移不重写底座。SDK resume不等于SQL exactly-once；确认绑定版本，提交前tombstone、未知ACK同键读取不重提；M05前不宣称生产持久任务。结果进入模型上下文须另审最小数据用途，既有只问题/必要字段授权不自动扩大至行/全历史。

## 6. 切片与下一步
S00（本轮）：保存LangGraph分支/归档，记录D070，更新需求和Skill，文档审计/Git推送。没有运行SDK。
S01（已完成）：只读官方release/许可与网关适配调查，已列确切依赖/隔离/预算/工具合同及D-M04B-SDK-INSTALL-071安装授权点；详见[SDK_S01_INSTALL_PLAN.md](SDK_S01_INSTALL_PLAN.md)。AIPlan当前DeepSeek不属于官方支持的Claude Code网关模型路径，真实网关仍需授权Claude模型与实测；不暗换路线。
S02（离线fixture已通过）：D071固定wheel安装后，SDK/CLI真实Windows子进程＋本地假Messages＋真实合成MCP验证load Skill→指标/受控SQL→明确确认→执行自动QA→回执发布；6项专项通过，150行聚合11325且结果行不回传模型。实现capability明确区分legacy和SDK，尚未迁移默认业务API/UI。详见[SDK_S02_OFFLINE_FIXTURE.md](SDK_S02_OFFLINE_FIXTURE.md)。
S02-MODEL-CATALOG（2026-11-03新增，D-M04B-MODEL-PICKER-075）：在M04-A单模型连接之上实现服务端多模型目录与工作台选择器。同一授权连接可注册多个model ID；每个模型独立测试/验证/启用；catalog绑定generation/config/model，模型变化使旧计划/确认失效；工作台选择器支持搜索/来源分组/状态，MVP默认`deepseek-v4.1-flash`；本轮不自动发现网关模型、不复制宿主Token、不生产。先完成目录/选择器基础，再把选中模型绑定到Agent/SDK runner。
  - 2026-11-03首切片已实现并通过本机回归：catalog多条目/独立测试启用/Agent provider按catalog引用解析/富选择器/设置页模型目录管理；606后端/19前端/44浏览器/types/build/pip通过，证据`project-control/modules/M04/evidence/20261103T101648Z/results.json`与`MODEL_PICKER_IMPLEMENTATION.md`。真实网关Web调用、SDK runner接入与网关自动发现仍not_run。
  - 2026-11-04 SDK/Web绑定切片已实现并通过本机回归：AI Plan且`anthropic_messages`的catalog模型经服务端绑定进入SDK runner的`web_catalog`模式；其余模型保留既有LangGraph路径。新增真实用户确认桥、任务级2 USD估算预留（8×0.25，D053不reset）、模型/语义/来源/Schema绑定失效、API层结果与质量回执复核、服务端engine标识与UI标签。最终613后端/20前端/44浏览器/types/build/pip通过，证据`project-control/modules/M04/evidence/20261104T032252Z/results.json`与`SDK_WEB_BINDING_IMPLEMENTATION.md`。真实DeepSeek Web、Claude官方支持、个人API的SDK绑定与生产仍not_run；未新增端点/供应商、未自动发现网关模型。
  - 2026-11-04 D-M04B-AGENT-EXPERIENCE-076 A / A1 已实现并通过本机回归：单源单表已发布指标增加受控筛选`eq/in/gte/lt`（最多5组、in最多200值、按字段类型参数化、AST白名单）、SDK工具可选filters/time_range、Skill 1.0.3、`AgentTask.answer`自然语言回答、实际表/指标/事件右侧摘要、终止式`request_clarification`（不执行SQL，补充后新问题）。最终617后端/20前端/44浏览器/types/build/pip通过，证据`project-control/modules/M04/evidence/20261104T062640Z/results.json`与`AGENTIC_SQL_A1_IMPLEMENTATION.md`。RAG、多表JOIN、企业Hive、导出/QA报告未实现；截图公司数据/SQL未复制。
S03：用户网页显式实际网关调用/取数、故障/版本/恢复/预算/安全测试；L2/L3/L4与JOIN按依赖逐项实施。M05–M08才形成MVP完整交付。

2026-11-04 D-M04B-AGENT-EXPERIENCE-077（用户明确要求连续对话 Agent + L1–L4 编排 + 业务知识 RAG）：A1 卡片式/终止式澄清被真实使用否定；下一阶段按 [AGENTIC_CONVERSATION_L1L4_PLAN.md](AGENTIC_CONVERSATION_L1L4_PLAN.md) 重做。A2 先修可靠性（发布后 max_turns 不丢结果、后端自动发布、16步/20工具/600秒预算）、连续对话 UI、可恢复澄清、报告；A3 做 L2 主题 Skill + L3 元数据/受控 SQL；B 做 M03 RAG；C 做公司 Hive/多源/导出/QA（需新授权）。只使用治理工具，不开放宿主 Bash/Read/Write/Key；截图仅交互参考，不复制公司数据/SQL。当前可靠性修复仅专项23通过，完整回归待新窗口。

## 7. CHECK/ACT验收与回滚
需实测：含糊问题能提出关键澄清；加载错误/恶意Skill无法扩权；指标匹配优先、无指标有依据转SQL；不支持adapter拒绝；无路由/无确认/跨owner/旧schema不能执行；每次取数必QA；无质量回执不能发布。涵盖超时/429/预算/取消/失联/重复确认/恢复，Prompt注入、Bash/文件/环境/网络旁路，黑白主题/键盘/窄屏/历史和真事件。
本轮最终602backend/17frontend/44browser/types/build/pip实际通过，包含9项SDK离线专项；旧593/17/44仅LangGraph baseline，未复用为本轮证据。真实模型/AIPlan、生产与整体验收not_run保持。self_review非独立审计，无用户验收不closed。
回滚使用codex/langgraph-baseline-20261103（92d0b03），旧方案见LANGGRAPH_C01_PLAN_ARCHIVE.md和LANGGRAPH_C01_PRD_ARCHIVE.md。不要删除数据/Key/历史/旧锁或强制重置Git。SDK与图未来比较同任务/工具/口径/质量/预算，记录正确性/澄清/成本/耗时/违规，不伪造基准结果。

## 2026-11-04 A2 连续对话与可恢复澄清（实现中，未验收）

- 对话按原问题→澄清问答→Agent回答/报告→嵌入结果证据排列；SQL/版本回执折叠，右侧只展示实际工具/字段/来源。短暂状态轮询失败保留已收到的结果，不把网络错误当成查询失败。
- 新增 POST /api/v1/agent/tasks/{id}/clarify：同一正在运行的SDK调用等待回答，不新建任务、不调用SDK resume、不新增费用预留。回答必须属于当前owner/generation/clarification_id/绑定，并明确同意问题外发；响应幂等，已答口径冲突拒绝。
- 最多两轮、每答1600字符，仍共享既有16步/20工具/6元数据/200K tokens/600秒模型与1260秒进程墙钟；等待不会自动延长整体预算或重置D053。回答不等于SQL授权，旧plan/confirmation失效，新plan hash包含澄清轮次；执行前另需显式确认和实时Schema重核。
- 澄清等待状态原子带ID/问题/计划失效；待答/超时不能规划/确认/执行。取消、版本变化、超时、已结束任务拒绝恢复；API复核前后重新核任务/计划，避免异步状态变化接受旧确认。
- 产品Skill 1.0.4；仅治理工具，无宿主Bash/Read/Write/Key权限，无公司数据/SQL或完整历史外发。只保留本机后台内存对话/任务，不是M05生产持久化；新的独立问题不自动继承历史筛选或查询结果。
- 本机合成SDK/MCP与UI专项正在验证，完整A2回归与真实DeepSeek复测待补。可靠性修复前置完整检查618后端/20前端/44浏览器/types/build/pip通过（20261104T074457Z）；此旧指纹不是A2整片证据。
- A3 L2/L3、B M03业务RAG、C公司多源/导出/Python QA未实施；真实Claude/生产/整体MVP仍not_run，M04仍DO/not_verified，无commit/push。

## 2026-11-04 A2 本机检查完成（真实复测/验收待补）
627后端/20前端/45浏览器/types/build/pip及源稳定检查通过；证据`project-control/modules/M04/evidence/20261104T082927Z/results.json`与`A2_CHECK_REPORT.md`，fingerprint `ddf9d400751aed4b4ca065da80447e1d481110318205052152e597413fbd451b`。同任务澄清/计划失效/幂等/取消与异步重核、连续消息/报告/实际工具进度、发布与有效usage门禁均已实现。服务已在最终检查后安全重启，Key缺失需用户重输；原授权来源/语义/估算账本保留49/60，余额2.75USD只够一次完整SDK复测，三项需补充授权而非reset。本轮真实DeepSeek/Claude/生产/MVP not_run；M04仍DO/not_verified，A3/B/C未实施、无commit/push。

## M04-B-AC05 / R-U31：常规 Agent 式连续交互（2026-11-04，D078）

用户再次明确：遵循L1–L4之外，收到问题后的交互必须像常规Agent，而不是纯卡片结果。此前D077/AC01–03仅笼统写连续对话，A2“短句＋大卡片”不构成本项验收。

1. 主聊天按实际发生顺序呈现**执行说明→发现/限制→必要澄清→用户回答→继续执行→最终正文报告**；旧过程说明保留，不被最终结果替换。模型公开回答与服务端工具事实说明区分，不展示原始thinking/思维链。
2. 实际Skill/元数据/计划/确认/执行/QA工具事件以紧凑标签/折叠详情穿插在过程说明中；只显示真实成功/等待/失败，不从截图复制工具、不用动画编排，不展示原始工具参数/路径/Key。
3. 一次问答可原任务恢复，回答后说明采用何种已确认口径；不可重新开卡片任务或重复已答槽位。SQL仍独立确认，预算与版本/权限门禁不变。
4. 最终主要输出是可阅读的正文报告（结论、口径、来源、质量与限制、下一步），支持安全标题/列表/强调；表格内嵌正文，卡片仅辅助证据，技术回执/SQL默认折叠。精确数字必须来自后端已发布结果，不让模型猜数；无结果不展示业务结论、文件或下载。
5. 当前无需把结果行送模型：后台事实说明+模型最终解释+后端确定性数值正文。逐条模型中间公开说明的流式脱敏/存储仍需后续受控实现；不拿固定模板冒充模型思考。
6. 可观察验收：从提交到结束至少出现已发生的工具事实说明，澄清与回答位于正确顺序；最终没有强制展开的大型成功任务壳，只读正文即可理解结果/限制；工具详情折叠；黑白主题/窄屏/刷新/失败保留正确。
7. 用户截图仅说明交互结构，不复制公司数据/SQL/文档/水印；截图中的Bash/Read/Write/http_request不授权产品宿主权限。L2/L3/RAG/下载/PythonQA需真实能力与授权，不提前伪造。

实施切片A2.1：治理事件生成顺序化公开说明/工具标签、原任务澄清穿插、安全正文渲染和内嵌结果表；不安装依赖，不调用真实模型、不扩大数据外发。完整本机检查和真实体验验收分开记录。

## 2026-11-04 R-U31 / AC05 A2.1本机CHECK完成，默认服务待手动加载
631后端/23前端/45浏览器/types/build/pip及源稳定全通过，证据`project-control/modules/M04/evidence/20261104T092140Z/results.json`和`A21_CHECK_REPORT.md`，fingerprint `dcbf6753a9f16844c1eccf1baaa19ff595b77af682993b84f17f30303a8b9dfd`。治理事件公开执行说明/实际工具标签/澄清问答按序、正文报告/后端数值/内嵌表格/技术折叠、Skill1.0.5已实现；不展示原始思维链，模型中间公开消息流仍待受控实现。重启命令被执行环境拦截，旧默认API尚未加载新字段，需用户手动重启本项目；真实体验验收not_run。D053余额2.75USD/49单位不变，无真实调用/公司数据复制/宿主权限/安装/commit/push；A3/B/C后续，M04仍DO/not_verified。

## 2026-11-04 A3-M1 已批准范围内的本机切片（实现/检查中）
业务目标：用户不知道字段名时，可检索本任务绑定的真实授权表/字段；L1未命中时，在已有批准口径内选择单表模板，再确认执行。不是开放整个数仓或让模型自行定义企业口径。

- 治理工具 list_authorized_tables/search_authorized_fields：只暴露当前source+semantic绑定的单表与实际字段，无结果行；本机快照分区未暴露，返回unknown/不可用不猜。
- load_topic_sql_template / propose_topic_query：L1先检索；有匹配拒绝L2，没匹配可加载已有canonical metric派生的版本1.0.0模板，含字段/粒度/时间/筛选合同与绑定回执。模板失效/错任务/错Skill/schema/澄清变化拒绝。
- 参数提案复用参数化聚合/AST/字段/预算/显式确认/MCP/自动QA与回执发布；自由SQL/新metric/多表JOIN/未选来源仍禁。不是完整企业主题Skill库，L3仅授权元数据发现基础，不代表任意SQL或跨表能力完成。
- 发现安全缺口：原_set_plan只比较metric ID，现改完整canonical定义比较，禁止同ID换字段/单位/算子；提交后禁止再规划。query_path从真实计划与发布回执产生，L1/L2在正文展示，路径标签与质量独立。
- Skill1.0.6指导已批准口径派生模板，新增元数据工具共享原6次预算，不增加token/turn/时间/费用；截图数据/公司凭证/宿主Read/Write/Bash/Key不开放。
- 当前仅代码/合成测试，完整CHECK、默认运行加载与用户真实复测分别登记；D05349/60/2.75USD估算不reset。A3完整L3无语义/自由SQL、多表、B RAG、C公司多源/导出/QA后续，M04未验收。

## 2026-11-04 A3-M1本机CHECK完成（非完整A3验收）
642后端/23前端/45浏览器/types/build/pip/源稳定全部通过，证据`project-control/modules/M04/evidence/20261104T101013Z/results.json`与`A3_M1_CHECK_REPORT.md`，fingerprint `4d39b9b48bd499383292b6526d9bea41d009dc71025e85928b2371555f1a7f0d`。已实现任务绑定单表/字段metadata发现、L1未命中时canonical批准口径派生L2模板与参数提案、模板回执/版本/预算/确认/MCP/QA发布、完整metric定义比较与提交后禁再规划、实际L1/L2路径和工具标签。Skill1.0.6/工具1.0.1/模板1.0.0，不开放自由SQL/新metric/JOIN/公司数据/host工具。用户已重启A2.1（新8000/5173监听18:01:32），A3改动在其后默认API尚未重载；本轮不打断用户服务，真实A3/Claude/生产/MVP not_run。D05349/60/2.75USD不变，未真实调用/安装/commit/push。完整L2业务Skill/L3/RAG/context/模型中间公开流等后续，M04未验收。

## 2026-11-05 A2.2 有界模型公开意图说明（实现/检查中）
依据D077/D078常规Agent交互要求，在实际工具调用间保留完整AssistantMessage中的公开TextBlock意图说明；不转发StreamEvent碎片或ThinkingBlock/思维链。安全门禁只接受未来计划/澄清表达，无业务数字、成功声明、凭证、路径、URL/SQL/代码；每条500字符/每任务4条，超限或不安全直接省略且不写原文诊断。

声明以model_public_intent独立标注“模型公开说明·意图，不是执行回执”；真实治理工具事实/质量/数值发布仍权威。runner与API镜像均复核同一门禁，重复消息ID不追加；提交/发布后停止接收意图。无新模型调用/工具/费用或历史/结果行外发，预算和确认/QA门禁不变。此片只在完整消息边界渐进展示，不是任意文本实时token流；未通过完整回归和真实体验前不作验收。

## 2026-11-05 A2.2当前本机CHECK完成，GitHub同步
669后端/23前端/45浏览器/types/build/pip/源稳定全通过，证据`project-control/modules/M04/evidence/20261105T024331Z/results.json`/`A22_CHECK_REPORT.md`，fingerprint `5affed8ff4be07d2e1e5086a81be2233cd41060ec98399140554458213495543`。完整工具伴随TextBlock有界未来意图、同ID拆块组合/unsafe消息毒化、双层门禁/4条500字、modelpublicintent来源标注已实现；不展示thinking/原始token流，unsafe中间原文不进失败diagnostic，无新请求/工具/费用或结果行历史外发。原MCP/QA/receipt/预算确认门禁不变。首次失败/重跑保留；默认服务与实模型尚未加载/验证，账本49/60估算2.75USD不变。此前基线702cabe已按D079非forcepush，最新增量推送另记真实receipt，未生产/未模块验收。

## 2026-11-05 D080通用架构职责调整（规划，不是新增实现）
以`project-control/ARCHITECTURE_V2.md`为新版行业无关职责设计：结构化请求/时间与槽位确定性落地、适用性L1-L4路线和失败分型、有界任务依赖、能力/Skill目录、状态/上下文/偏好/知识/资产分离、来源与QA/方法证据分轴。保持D070SDK主线和已有模块验收。M04-S1合同→S2时间槽位→S3目录路由→S4复杂任务→M03-B知识检索→原M05后续；依赖/新口径/数据/安装/费用仍独立门禁。当前669/23/45是旧运行证据，V2仅规划且未用户验收。机密原始资料独立私有归档，不落公开项目；此处仅泛化职责，脱敏不等于IP公开许可，本轮新衍生文档不自动推公共仓库。

## 2026-11-05 D081限定发布授权
用户明确批准本次脱敏通用架构、PRD、规划Skill及项目交接进度同步既有GitHub主项目。授权仅此通用规划集合；保密原始资料/PDF/逐页摘要/内部业务细节与私有定位不在公开范围。后续新增来源或衍生材料仍须复核可公开范围，不将本次批准推导为数据/模型费用/安装/执行权限/部署或模块验收。
## 2026-11-05 M04-S1 最小合同切片（R-U32 / AC06，离线实现）

用户本轮明确要求在 revision208 继续实施S1；不重建/重置模块，D070主线与D053账本保留。

- 用户任务：业务用户后续追问时，后台不能把其他owner/会话/旧版本口径或未同意的数据带入模型。默认连续对话/黑白主题/真实pipeline/证据分层不变，不新增业务JSON表单。
- 输入输出：`agent_v2_contracts.py`提供RequestIntent、ContextEnvelope、TaskPlan（m04-s1.1）。严格类型、未知字段拒绝、不可变元组；只传批准候选/证据及工件合同引用，不含原问题正文、摘要、历史、结果行、Key、路径、SQL。
- 服务端边界：Binding冻结owner/conversation/task/generation、model ref/version、semantic version/revision/hash、来源version/schema hash、authorization version。ContextGrant只能由可信服务端构造，逐次核当前授权/同意/请求hash/字段/引用/候选/预算；客户端不能自签grant。这是离线合同验证器，尚未从真实服务组装grant，不能称生产授权已完成。
- 意图落地：目前只候选/未决槽位，不做自然语言理解、日期/枚举解析或批准目录匹配。legacy AgentRequest→RequestIntent保留原API，空conversation只在新bridge拒绝，旧接口未改；不默认跨任务继承历史。
- 任务计划：最大4节点的合同测试上限，不授予4个实际任务/子Agent预算；仅serial且execution_enabled=false。验证节点/产物唯一、输入对应依赖、无环/未知/自依赖、来源/字段范围及token/tool/turn总和。输入输出grain/unit/coverage/schema必须声明引用；实际引用解析、比较期间、单位/覆盖一致性、分母/零值/加权合并检查属于S2/S4，不在本轮冒充已执行。
- 预算：不改既有200K tokens/20tools/16turns上界或预留策略；服务端grant可进一步收窄。无收费字段/充值/重置入口。投影UTF8字节数作保守局部容量检查，不是供应商实测token数，也不覆盖完整prompt/tool循环或实际账单。
- 合成检查：`services/api/.venv/Scripts/python.exe -m pytest services/api/tests/test_agent_v2_contracts.py -q`。金标准独立行业无关：有效请求与严格投影、有效无序DAG、owner/model/semantic/source/schema/generation/撤权失效、同意真假、隐式行/历史/Key等拒绝、预算总和及legacy无正文桥。初始Literal True接受整数1及model-before/strict JSON tuple兼容失败已修，断言不放宽，记录留证。
- 非目标：未注册新HTTP/MCP工具、未修改现有SDK/执行/确认/QA/receipt入口；真实Claude、V2 SDK集成、默认latest加载、浏览器新路径/用户验收、生产/MVP not_run。没有安装、新公司资料/模型输入/权限、默认服务重启、commit/push。
- 回滚：移除独立新合同/测试即可退回既有路径；不删既有模块/测试/证据，不触碰数据或账本。S1未接默认路径，无运行迁移。
- 下一步：先完成本轮回归/self_review，再在既有本机合成fixture范围组装真实服务端grant/绑定和受控检查；仍无收费/外发许可扩大。S2时间槽位→S3能力适用性/目录→S4复杂合并→M03-B授权RAG→M05后续不跳过。

## 2026-11-05 M04-S1 服务端受控集成（AC06 / R-U32）

- 服务记录→合同：`sdk_s1_context.py`从当前开发身份、SourceStore、SemanticStore、model catalog及SDK任务记录构造可信grant/bundle；源/模型/语义/generation/owner/同意变更拒绝。字段/metric/语义/澄清均为opaque引用；只绑定本任务实际消费的单源，其他选中来源不扩权。
- 接入点：SDK start在预算预留之前生成并检查合同；配置写入之前重核；原confirm/clarify真实metadata复核复用同一次describe，再验S1。未新增MCP/HTTP工具或更多模型prompt；grant/bundle不写runner配置、不进业务API，不读取行或完整历史。
- 澄清：回答已在原明确同意路径确认后，刷新请求/回答hash、同意引用与bundle；旧上下文拒绝，旧plan hash/confirmation tombstone防旧state快照复活。回答重复幂等，原任务/预算不新增。取消/结束/撤回同意不能继续使用上下文；UNKNOWN不重提。
- 兼容：旧空conversation请求保持可用，内部仅以task:id隔离，非跨会话记忆。新合同operation=explain/单节点/0执行资源，仅代表上下文工件，不假装已解析查询/粒度/单位/时间覆盖。
- 产品路径不增加表单/按钮：业务仍提问→必要澄清→另确认执行→真实QA/receipt报告；失效给固定可行动文案，后台合同不是用户技术任务。M01/M02/M04-A/M03已验收界面/合同不改。
- CHECK：17项实际服务/合成元数据（runner禁用，零模型调用）+84合同共101passed；现有完整SDK CLI/假网关/真实合成MCP回归另核，不用101代替。初始14fixture事件循环错误已修，98中间结果与失败摘要保留。
- 边界：来源/字段来自已批准当前单表语义；本轮不读取默认公司来源/ledger，不新调用模型/增加权限/收费/安装/重启/部署/commit/push。内部grant是开发身份授权快照，不是生产认证；模型实际消费新的投影、完整V2/S2-S4、默认latest及真实Claude/生产/MVP尚未验证。
- 回滚仅两处服务gate/一个新helper及专项测试；不删原代码/数据/预算/失败证据，原SDK/Skill/确认/执行/MCP/QA/发布gate保留。

### 紧邻 S2 最小实施计划（已有D080顺序，不新增权限）
先离线确定性时间/目录槽位：reference_now必须带时区，显式IANA timezone、批准calendar_version/data_cutoff；仅完整明示日期与已定义自然日/期间规则，不默认工作日/地域/周界/币种。无批准日历、相对时间歧义、目录多候选或过滤值无证据时返回可澄清槽位，不猜默认值。模型只提结构意图，服务端落地半开区间及固定版本目录引用；越权停止。先行业无关合成日期边界/时区/覆盖/枚举/歧义金标准，再同一有界治理入口集成。新向量检索/模型/依赖/数据/调用费用仍另核；不自动展开S3/S4或M03-B。


### S1本轮最终CHECK（2026-11-05）
772后端（覆盖19服务专项+84合同）/23前端/types/build/pip/source-stability通过；`project-control/modules/M04/evidence/20261105T061409Z/results.json`，fingerprint `22ed0d6b8a55432f3320512120585f7c8652a789707784e1e2efd752a06c0a2b`。首770/source-change检查stale保留；最终补充澄清写入前同意复核和旧plan回执发布拒绝。S1服务层/SDK治理入口局部self_review通过；新投影仍仅后台检查，不追加模型prompt或新工具。下一步S2确定性时间/目录槽位，完整V2及真实/默认运行/浏览器/生产/MVP仍not_run，模块未验收；无收费/默认ledger/安装/扩权/重启/commit/push。

## 2026-11-05 M04-S2 离线时间与批准目录（R-U32 / AC06）

- 已实现`semantic_resolution.py`：TemporalIntent/CalendarPolicy/TemporalResolution及批准目录/SlotProposal/SlotResolution；仅离线确定性函数，不注册API/SDK工具，不读数据行，不替模型固定全部思考路线。
- 时间输入必须aware reference_now、显式IANA timezone、批准calendar_version及data_cutoff_exclusive。Policy为可信服务端输入并提供可证明的截止上限，不接受提案夸大数据覆盖；用户可限制更小范围。日历只支持已明确批准的Gregorian civil days，无工作日/周界/地域/币种默认值。
- 本切片范围：明示半开日期、today/yesterday/last_complete_days（最多366个完整自然日）。UTC边界按实际本地midnight转换，23/25小时DST日保留；不存在/歧义边界、缺槽、日期溢出或范围超数据截止需澄清/拒绝，不偷偷截断或退回主机时区。周/月/自定义营业日与自然语言抽取尚未实现。
- 目录候选只用批准引用、版本、证据和enum parent；unknown/越权/错误kind/parent拒绝，多候选澄清，不按排名猜默认值。evidence由可信目录输出，不允许提案自证；不引入分类模型/向量库/嵌入/新依赖或费用。
- 35项行业无关合成时间/目录金标准检查通过：时间相对基准与跨时区日界、DST/闰年/跳过日期、缺条件/隐式字段/布尔/范围拒绝、cutoff不能越受信上限、完整输出必须具备证据、目录版本/候选/parent/外部引用失效。初始12失败由通用Ref不允许IANA斜杠，改专用ZoneName，S1规则不放宽；29中间与35最终专项保留。
- S2-A/B只是离线检查；S2-C仍需将真实已批准TimeMeaning、calendar与source cutoff/enum证据绑定S1 grant，再接SDK治理入口。没有真实源截止证据则澄清，不从列名/样本猜测。SQL确认/权限/预算/QA/receipt/UNKNOWN不重提继续由原Harness控制。

## 2026-11-05 D082 项目双图与持续记录

- 用户授权新增可更新架构图与项目进度图，选择本项目内独立HTML/脚本，非业务首页替换或GitHub部署。目标用户是项目负责人/作品审阅者：看清能力依赖、已做步骤、已验收范围与仍有门禁，不需要读SQL或原始日志。
- `project-control/dashboard/index.html`包含架构/进度两图、显式黑白主题、模块详情和步骤；layout.json是行业无关标签与items/tests/source_paths映射，progress.json仍是唯一状态源。M01/M02/M04-A/M03按原本机验收发荧光；M04仍DO/not_verified，无荧光。M02原pending历史/扩展项仍灰，不因父模块有限交付验收被造假改绿。
- Step绿需implementation done、test passed/exit0、有效SHA证据及对应源码仍与检查sources.json一致；源变化或证据失效标复核。所有当前step done也不自动关模块；module荧光需closed、delivery决策与audit证据。图不是生产/业务正确性证明。
- 一键`view-project-progress.cmd`仅开127.0.0.1:8765独立只读图表，3秒获取脱敏状态，有变化时保存生成快照；不接8000/5173/模型/MCP，不读默认数据/账本。端口被占用失败，不杀现有服务。file模式明确为快照，不假装实时。
- AGENTS新增每个checkpoint后运行`services/api/.venv/Scripts/python.exe scripts/project_dashboard.py`，无需手改颜色。生成文件与状态不能循环互作真源；布局/模板被纳入check源码清单，index/status动态快照不纳入，避免每次进度刷新让代码证据伪过期。
- 安全：导出只含固定标签/ID/枚举状态/计数/ISO时间，不含工作历史/decision原话/owner/地址/Key/原图PDF/公司资料/私有定位。服务仅提供/、index.html、status.json，不开放工作树/证据树，拒绝越界/链接引用；快照脚本安全转义，DOM textContent展示。
- 检查：7图表合同/loopback更新测试＋7图表浏览器走查（两图/模块/黑白主题/移动/快照说明/无JS异常）通过，截图真实渲染；非独立用户研究，不复用旧45业务browser证据。初始Chrome个人目录缺失，明确使用已安装Program Files Chrome复跑，无安装/跳过。
- 本轮完整非browser回归进行中，S2 SDK实际集成/默认latest/真实Claude/生产/MVP均not_run。D070/已验收模块/D053不reset，未新安装/模型调用/数据或宿主权限/默认服务重启/部署/commit/push；M04未用户验收。只更新本项目AGENTS工程图约定，未改其他/安装Skill。


### 2026-11-05 S2-A/B与工程双图最终CHECK
814后端/23前端/types/build/pip/source-stability通过，`project-control/modules/M04/evidence/20261105T065546Z/results.json`，fingerprint `06eda066e39fa6ac93168a90ee0c9ae3bd4bdf48e3c022ddcdb37c6310977512`；图表7浏览器/5实时页检查通过（非业务45browser），4模块本机验收荧光/4已检查步骤绿色，其余保留未完成。每checkpoint通过project_dashboard.py生成快照，用户一键启动后实时更新；无GitHub发布/默认服务重启/真实调用/账本/安装/扩权。S2-C可信日历/来源截止/目录与S1治理集成为下一步，完整V2/默认latest/真实Claude/生产/MVP仍not_run，M04未验收。

## 2026-11-05 S2-C1 任务绑定协调器与确认门禁（局部集成）

- `sdk_s2_coordinator.py`内部服务从当前S1 grant/真实SemanticStore生成批准metric与grain维度目录；不把所有metadata字段或任意值当已批准枚举。TemporalAuthority必须由可信服务端明确提供owner、sem版本/hash、source版本/schema、时区/日历版本、固定aware基准、截止上限与证据引用，并与已批准TimeMeaning比对；没有HTTP授权写入接口，不从用户提案/字段名/数据最大值推定权限或截止。
- 结构提案只带request/contextHash、metric/dimension引用与时间意图；解析回执绑定当前上下文、目录版本与时间证据hash。提案不能覆盖受信reference/timezone/calendar/cutoff；未知候选/类型/重复维度拒绝，不换路径绕权；缺日历/唯一目录候选返回needs_clarification并使旧plan/confirmation失效。
- 原SDK Web确认写入前与结果发布入口检查S2回执（仅当此任务进入S2协调器）：必须metric完整定义/单表/schema/grain/已选维度/time范围与回执一致。非UTC可确定性解析但当前UTC-only执行适配不支持时明确拒绝，不把23/25小时的民用日期硬套UTC。新筛选没有已批准枚举证据则拒绝，不开放任意值或Python。
- 同提案/同上下文/同证据解析幂等，不新增预算、不让旧确认无理由丢失；修改条件会tombstone旧plan。澄清回答清解析回执但保留S2 gate，回答不是跳过重解析/执行确认的授权。source/model/同意/上下文/calendar变动在确认前再验，submitted/UNKNOWN不重新解析或重提。
- 27项实际服务与独立合成集成检查＋35离线共62passed；测试使用真实SourceStore/SemanticStore/MCP describe、原确认文件、实际合成日期区间聚合与自动数据质量判断。新测试SDK runner禁用，聚合由测试明确调用，不冒充新模型工具→自动执行链已完成。初始22失败/36通过因fixture新建同域重复metric，被真实alias-conflict拒绝；fixture改同pack版本升级，原保护不改。中间23passed保留。
- 默认旧任务未进入S2协调器时保持既有API/SDK行为；本轮不新增模型prompt/MCP/HTTP工具、来源权限或业务页面。内部服务方法尚无模型槽位工具桥；needs_clarification解析回执尚未接runner等待/回答交互，不能称完整可恢复S2已实现。日历/截止证据仍内部session合同，生产管理/持久化/实际管理员审核不在本轮。
- 工程图将S2-C拆为C1“任务绑定解析与确认门禁”与C“SDK槽位工具桥与可恢复澄清”，只有各自真实证据通过才绿，整个S2-C required仍not_run。parent M04保持未验收无荧光；S1受影响源码等完整回归重新验证再恢复绿。
- 用户价值：避免补充条件后执行旧日期/指标；缺条件有明确说明，已确认条件不无故再问。当前门禁只后台集成，业务连续对话/主题/历史/真实pipeline不变，不增加用户JSON任务。真实用户可发现/可恢复路径需后继工具桥检查，不能用本轮开发测试替代用户研究。
- 回滚仅撤新增内部协调器/确认发布gate与测试，保留原预算/权限/Skill/MCP/QA/receipt与旧失败；不删除默认数据/账本。无模型调用/保密资料读取/费用/依赖/权限/默认服务加载/部署/commit/push。

### 下一最小切片：S2-C 工具桥
将结构时间/目录意图通过服务器允许的既有工具扩展/新增固定版本工具传递，产品Skill与server exposure一同审计；需要在SDK/CLI合成fixture实际验证slots→受信authority→澄清等待/回答→重新解析→计划确认/执行/QA/receipt。无authority时不猜日历/截止/枚举；不向模型外发结果行/全历史，不扩大工具白名单或免费预算。先合成工具协议/状态/取消/幂等检查，不自动真实模型收费。跨时区执行适配与枚举审核来源保持单独未运行门禁。


### 2026-11-05 S2-C1本轮最终CHECK
841后端/23前端/types/build/pip/source-stability通过，`project-control/modules/M04/evidence/20261105T074528Z/results.json`，fingerprint `5e8bd811184954707c5017788c4acd909724c7a6cfcc4d4e13eac99e3dd2875d`。27新任务绑定服务/合成测试和原SDK合成回归通过；S2-C1局部self_review，不是新SDK槽位工具桥/实际澄清链或真实模型/生产验证。图表C1与后续C工具桥分别记录，父M04未验收。下一步原S2-C工具桥/同任务澄清实际合成链，仍无新收费/数据/安装/宿主权限/默认加载/部署/commit/push。
## 2026-11-05 S2-C 固定结构槽位工具桥（实现检查中）

- Web SDK新增固定`propose_structured_query`治理工具；仅Web server配置`structured_slot_bridge=true`可曝光，fixture/real_gateway_experiment拒绝启用。新增的是本项目受治理查询合同，不是宿主Shell/Read/Write/子Agent/网络工具。产品Skill升级1.0.7指导用批准metric/dimension/结构时间意图，经同任务澄清后重新提案，原执行确认/自动QA/receipt发布不可跳过。
- `workspace_slots_v1`单飞IPC固定在server生成的任务runtime目录，payload无路径/owner/权限/秘密/行；包16KiB、任务≤20槽位请求，继承原16turn/20tool/200K/600s上界，槽位等待≤既有确认时限，不重置任务或D053。文件/父链拒绝link/junction，响应校验protocol/id/binding/status/receipt/hash，超时拒绝，不自动重试。
- SDK backend验证Skill/route，再把候选ID/批准grain维度/结构时间送服务端；parent从当前S1 grant/真实SemanticStore/S2 authority构造内部提案/解析回执，绝不由模型自签calendar/cutoff/授权。模型提供基准/时区等字段不等于批准，不能覆盖受信source合同。没有authority则调用原runner wait_for_clarification；若metric已明确仅问缺时间证据，不重复问已知指标。普通回答不创建日历/截止权限。
- `ANSWERED`后模型在原SDK invocation再次调用结构工具，parent使用澄清后的current grant重解析，旧receipt/plan/confirmation失效。成功仅按回执建立原编译器计划，plan hash含解析回执；另需用户确认→真实MCP执行→自动QA→receipt发布，数值留backend。无法支持的非UTC执行明确停止，不把民用日期解析假装已完成执行适配。
- 错版本/越权/未审核候选不能改用旧工具洗白；parent S2 pending确认/发布gate继续生效。默认旧工具不进入S2时兼容保留，旧无slots plan hash格式保持；已提交/UNKNOWN不再提案。新tools server v1.0.2仅bridge启用时，其他模式保留v1.0.1。
- 实際检查：真实SDK CLI+loopback假Messages+真实自有合成MCP已经走通澄清/回答重提和受信UTC时间范围；完整新测试还覆盖等待取消、错binding/超包/模式禁止/响应完备性。较广SDK/Web专项首68pass/1fail仅旧Skill版本断言，更新显式1.0.7后完整回归中。首时间工具Schema $defs嵌套解析失败，改到MCP tool schema根部，不改输入断言或权限；失败保留。
- 沙箱权限已改变：原生临时目录/OS pinned budget句柄被拒后，按工具审批运行仅本机合成测试/完整回归；未绕过产品权限/沙箱、未放松断言，不安装CLI或依赖。默认8000/5173未加载/操作，真实模型/Claude/企业source/生产/MVP仍not_run。
- 本切片只支持已批准metric/grain和有显式受信证据的UTC时间，业务枚举审核来源/日历截止管理员authoring/跨时区执行适配/完整S3-S4-RAG未实现。真实用户体验验收另需真实授权调用，不用合成fixture当用户研究。无原图PDF/公司信息/私有定位读取或外发，无新费用/默认账本/依赖/权限/部署/commit/push。


### 2026-11-05 S2-C槽位桥最终CHECK
854后端/23前端/types/build/pip/source-stability全部通过，`project-control/modules/M04/evidence/20261105T094430Z/results.json`，fingerprint `0727407cdbd9f4a8c6c95f19ded11ee92f9fb598ba33fefb03a9c182697468e9`。包含13新固定协议/真实SDK CLI合成桥测试；额外无批准日历CLI检查1passed。Skill1.0.7与Web-only MCP1.0.2；同任务澄清→重解析→显式确认→真实合成MCP/QA/PASS→receipt publication实际验证，取消/错task/包limit/禁fixture模式等拒绝通过。S2-C有限本机切片CHECK完成，图表标检查绿但M04未用户验收；真实日历cutoff/enum管理提供者、非UTC执行、实际模型/new projection解引用、defaultlatest/生产/MVP保持not_run。下一步S3能力适用性、版本化能力/Skill目录与路由理由/失败矩阵，沿用当前依赖，不新训练/向量服务/宿主工具/收费/安装/数据/默认加载/部署/commit/push。

## 2026-11-06 S3-A1 能力合同、适用性与失败分型

- 已实现`capability_routing.py`：CapabilityManifest、RouteContext、Applicability、RouteDecision、FailureFacts/Disposition与有界backend-only CapabilityDirectory。全部strict/extra-forbid/frozen合同，不产生查询/模型/权限/自动重试。
- 适用性检查按当前已批准能力/任务、source kind/dialect、metric/canonical合同、Skill固定版本/hash、允许工具集合及剩余预算。L1匹配则L2/L3不适用；L2适用则L3不可作为降级；L3只描述旧受限canonical单表SQL，available tools/合同不足拒绝，不冒称企业自由SQL。L4尚无实现/审核，明确NOT_IMPLEMENTED，不提供假RAG。模型可以选择适用能力，安全合同不决定整个推理图。
- descriptions只返回作者通用描述/版本/适用性原因，不读Skill正文/任意目录。directory.select发随机opaque backend token，scope绑定owner/task/请求hash/授权/binding/Skill/预算；manifest或上下文变化后旧回执失效。最多8能力/60回执，重复ID/工具/tasks/不一致预算拒绝，不允许模型自签权限。
- 失败矩阵：permission拒绝立即stop/request access；UNKNOWN/不明提交只查既有receipt、不另key/引擎重提；QA失败即便已执行也保留整改证据，不重新选能力洗白；取消停止。仅read-only+确证未提交+仍授权+剩余budget/retry允许最多一次读重试（合同建议而非自动执行），其他传输错误不假设未提交。
- 现有SDK `_safe`工具错误输出增加固定recovery字段，exact known错误code映射，默认SDK_TOOL_FAILED保守stop_read_error；无原始异常/Key回显，无自动重提/工具/费用/改变publish成功。只有no_match/unsupported说明可重新评估适用能力，不授予旁路。
- 55专项通过（46初合同＋9执行wrapper/边界），覆盖13适用性理由、L1/L2优先、未实现L4、owner/task/绑定/授权/request/skill/budget变更、未知token/manifest/capacity、审核状态、7失败金标准/只读重试条件/已提交/QA/额外字段、真实_safe错误提示。68中间SDK专项passed；完整源冻结回归中。Pydantic警告来自model_copy不合法bool探针，strict reparse实际拒绝，未隐藏警告或放宽断言。
- **局部边界**：CapabilityDirectory尚未从实际服务绑定生成全部RouteContext，也没有新的SDK能力select工具、执行入口validate(token)接线；不把55合同测试当新能力路由已运行。现有SDK流程仍按已批准版本工具，recovery只是机器可读说明；Skill description→body审核目录属于S3-B尚未实现。
- 工程图S3-A拆为A1“能力合同与失败分型”与A“SDK能力选择与路由门禁”，独立items/tests/source映射；全S3-A/S3-B保持未完成直到真实集成证据，不自动验收M04。当前未来list没有authoring/向量检索/分类模型/embedding服务。
- 用户任务：安全说明“为何不能执行/下一步是什么”，减少不适用能力盲试；不在默认业务工作台新增技术表单。API/黑白主题/历史/真实pipeline/正文QA与receipt保持，错误说明不冒充真实用户研究。
- 回滚只撤独立模块、SDK安全错误recovery附加与专项测试，不删旧图引擎/测试/证据或默认数据/账本。真实Claude/defaultlatest/生产/MVP及新capability SDK集成/Skill检索not_run，无默认来源/保密材料/hostKey读取、安装/真实费用/数据权限/默认服务加载/部署/commit/push，D053不reset。

### 后继S3-A/S3-B最小集成
从现有服务端任务/model/semantic/source/schema/Skill版本及剩余资源组装可信上下文；SDK通过固定工具读取能力description、显式选择返回route token，执行入口重核对应能力/工具/当前合同，旧route与clarification变更失效，不信模型权限字段。Skill目录description检索后只加载项目批准且固定hash正文，实验/自动生成候选不得自动执行。实际SDK/假网关/合成MCP跑route→工具→确认→QA/发布及fail矩阵；不安装向量数据库/新模型/索引服务，不开放host文件工具。


### 2026-11-06 S3-A1最终CHECK
909后端（55新能力/失败合同测试）/23前端/types/build/pip/source-stability通过；`project-control/modules/M04/evidence/20261106T011031Z/results.json`，fingerprint `e62d7d310ee064e8dc8a21a1bac5c701df13330e36dee606b3041a81404e3eaf`。S3-A1局部self_review完成，SDK_safe recovery conservatively不给自动retry/submit/publish；整个S3 SDK选能力/route gate与Skill目录仍待集成，真实Claude/defaultlatest/企业授权/生产/MVP not_run。图表S3-A1单独绿，父M04不验收。下一步真实服务端context→能力description/选择→route token执行门禁，再description→批准正文加载；不新训练/模型费用/数据权限/依赖/默认服务/部署/commit/push。

## 2026-11-06 S3-A/S3-B 合并实施与D083连续推进

D083本轮用户明确要求已批准低风险工作无需每step手动继续；不是费用/权限/安装/部署/Git/模块delivery自动批准。沿用D070 SDK+Skills+server Harness，未引入新框架/向量索引/模型或宿主工具。

- 新`SdkCapabilityGate`从parent当前S1 context生成的固定scopeHash、隔离runner auth/model/source/schema绑定、backend实际语义匹配/Skillhash/route/澄清、受限tools与当前预算组装RouteContext。模型没有owner、授权版本或context输入字段。parent仍复核当前model/semantic/source/live metadata/明确同意，配置变更/撤权不靠提示词放行。
- Web仅服务器`capability_scope_hash`批准配置才曝光4固定工具：list_capabilities/select_capability/list_skill_descriptions/load_approved_skill。description先于正文，模型在适用性范围选能力取得opaque backend token；选中后必须按current token加载批准Skill正文，然后危险计划/确认/执行/自动发布前版本/hash/当前上下文再核。parent发布核能力层/manifest/Skill/初始scope的补充回执，缺失/错任务不可发布。
- 当前批准目录只有一个data-query Skill，单表L1、canonical L2；Web未支持的L3工具不在有效集合，L4 unimplemented不伪造知识检索。Skill1.0.8/Web MCP1.0.3；fixture/experiment无scope不曝光新目录。Skill来自独立runtime插件固定路径，模型只给id/version/token，不给路径；文件与父链link/junction、32KiB、精确SHA/版本声明核验，未知/生成/实验候选不加载。新正文只本项目通用查询Skill，不带公司信息/数据。
- **迁移兼容范围**：新选择gate在开始list/select后始终有效，不能回旧SQL/模板工具洗白错误；尚未使用能力目录的已有受治理旧路径继续兼容，仍需原Skill/route/权限/AST/确认/QA/receipt。本切片验证新版选择流程，不声称已强制所有legacy任务改用新目录或生产迁移/验收。
- 新route/澄清令token/正文加载状态失效；已提交不重选/改变既有plan；结果不明或QA失败只查/保留证据，不换模型引擎洗成功。选择时保留至少两次正文目录工具+原pipeline所需工具预算；执行时每tool在handler已扣，不对第20次工具/同次自动QA发布重复收费，不扩大16turn/20tool/200K/墙钟和D053预留。剩余budget改变不伪装身份版本变化；权限/语义/manifest/Skill/owner/request变化会失效。
- 真实SDK CLI+fake Messages+真实合成MCP：L1选择/正文/确认→QA/PASS/publish，L2模板同链，以及未实现L4拒绝未执行通过。直接gate测试涵盖错scope/版本/hash/manifest、未知Skill/路径、没有selection不能计划、route/clarification失效、body加载后篡改、parent回执缺失/不一致、预算边界。新测试初fixture正文read_text换行规范化与精确加载bytes断言冲突，改fixture按原bytes.decode比较，正文hash完整性不放宽。
- 实际SDK泛型异常仍保守机器recovery不自动重试；新增capability/Skill拒绝映射停止当前权限路径。父级currentmetadata与receiptgate非Skill/prompt/hook本身认证。业务UI、黑白主题、历史、真实pipeline不改；技术manifest/内部hash不变成业务首页JSON任务。

## 2026-11-06 S4-B1 离线授权工件合并金标准（连续实施）

- `asset_merge.py`只处理可信后台调用者已解析并验证的2–4个工件记录，无model/MCP/SQL/任意公式/Python代码/scheduler/parallelAgent/持久/发布接口。原S1 TaskPlan与模块范围不reset；这是S4-B1算术/安全金标准，不代表完整S4-A任务协调/多工件SDK执行已实现。
- caller-verified asset合同必须owner/auth版本/source版本/semantic版本/dimension/grain/unit相容、完整SHA/执行QA receipts/SUCCEEDED/PASS或WARN/无截断；不按样例最大值猜总体、不把未知行补0。原数据/数值留后台，最多100key*4工件、定点数字精度/长度限制，NaN/Infinity/巨指数/隐式float拒绝。
- 操作仅明确可加性并连续无gap/overlap的sum_disjoint，等长且不重叠期间difference/relative_change，以及同期间同单位ratio；无简单平均/跨源JOIN/因果声明。分母0返回null并WARN、负分母WARN、空输入/输入QA_WARN透传限制；result.backend_only，不生成下载/已发布成功。
- 30独立行业无关合成金标准检查通过：精确Decimal/比例与比较、单位/授权/粒度/版本/回执/指纹/覆盖/零值/数值预算拒绝，不用真实经营记录或私有指标案例。真实工件句柄服务/ACL解析/持久receipt、任务DAG协调和SDK多结果发布仍是后继S4集成门禁；该内部记录无法让用户自签授权。
- 图表S4-B拆B1合并金标准与B多工件/任务发布集成，各自证据/source匹配才绿。S3-A/S3-B与B1源冻结完整回归中；无真实模型/默认数据账本/保密原图PDF/公司信息/私有定位/hostKey读取，无安装/费用/权限扩大/默认重启/部署/commit/push。M04仍DO/not_verified未user delivery。

下一步继续S4有界任务/授权工件引用与多结果QA/发布最小合成集成；不可把单独hash合同当生产资产授权。新保留/持久/外发/方法/真实业务数据需求进入原M05与费用权限门禁，遇此类人工决策才询问。

### S4后继最小集成合同（不跨M05）
下一切片先实现本机session级、服务端owner/task绑定的工件引用注册和读取，不新增生产存储/历史恢复/保留策略。注册只能来自原MCP执行+QA+publication已验证内部记录，并冻结完整metric定义hash、unit/grain/dimension、source/schema版本、实际时间覆盖、输入行完整性与执行/QA回执；浏览器/model只能引用ID，不接收/自签result或权限。当前offline merge仅依赖trusted caller验证这些语义，不能用普通hash自证企业ACL/不同指标可比性。

用原S1 TaskPlan验证最多4node、依赖/inputs/outputRefs、逐节点当前授权/预算，串行处理已存在的资产，不自动派生额外查询、多Agent、JOIN或Python代码。需要新数据的子任务返回原取数主干等待明确同意/执行确认；未授权scope拒绝而不偷偷用缓存/历史值。合并只执行已定的安全operation、核grain/unit/time/metric兼容与分母，最终新QA/限制/inputs provenance需receipt后才能结果卡/报告发布。实际SDK/假网关/合成MCP至少跑两个明确查询工件→授权引用→有界计划→比较/比例→受控结果发布/取消/撤权/版本变更金标准；不能把离线S4-B1当此全链已经实现。


### 2026-11-06 连续S3-A/S3-B/S4-B1最终CHECK
958后端（18新增SDKgate/Skilltests+31工件合并gold）/23前端/types/build/pip/source-stability通过；`project-control/modules/M04/evidence/20261106T014049Z/results.json`，fingerprint `729a9d7728fe96e1ee063abd1d6415e48f200568f8b488c3df3df3281f886d3d`。真实SDK CLI/假网关/自有合成MCP L1/L2/拒绝/Skill正文/QA/发布链检查；当前一条批准Skill目录有限本机范围，legacy治理兼容不冒称企业全任务迁移。S4-B1离线金标准通过但S4-A任务/asset引用与S4-B真实多结果QA发布未实现，M04未用户验收。后继S4最小当前session授权资产/有界TaskPlan集成继续按D083，不需逐step人工继续；新费用/数据/安装/默认服务/保留/生产/部署/Git/模块验收仍需人决定。

## 2026-11-06 S4 当前session授权工件与已有结果复用（有限切片）

- `merge_tasks.py`从**原已发布SDK任务记录**注册artifact，不接受模型/浏览器自签数据或ACL。核owner/非空conversation/task/runtime、source/model/语义启用版本、完整批准metric定义+filters/hash、source/schema/grain/dimension/unit、UTC TimeMeaning与显式period、全输入/无截断、有效query/QA/publication receipts；null值/未定义期间/跨会话/未成功/改结果或回执拒绝。注册数据固定tuple与fingerprint，句柄不是外部用户grant。
- 请求只给2–3原taskIDs、conversation、操作/幂等request；最多60session artifacts/merge tasks，公开响应无owner/database/key，oldIDs跨后端重启失效，不把内存状态称M05正式资产/历史/认证。重用相同request幂等，改操作/ID冲突拒绝。
- 实際构建现有S1 TaskPlan最多4node：2–3已授权input contract引用→唯一merge output，serial/no-execution flag保留；不把modelTokens=1合同cap误作收费或新的SQL授权，实际merge没有model/SQL/tool调用。当前计划为server机械生成，**尚不是模型自主提出任意多结果查询/新SDK merge tool**。图表task层再分已发布工件/固定计划与future SDK自主桥，不能把局部合并当全部S4。
- 提案先确定性核unit/grain/完整metricfilters/coverage/可加性，用户另显式boolean confirmation才计算/发布；确认对每input再经原MCP metadata复核source/schema，不查询新业务行、重复model或重新预留D053。await后再核取消/授权/原result/plan hash，TaskPlan重解析、input refs/owner/generation不符拒绝。已发布合并在read中发现撤权/版本/result变更会expire并清旧rows/receipt，不继续当有效结果。
- 自动merge QA复用离线金标准：连续无gap/overlap期间可加sum、等长不重叠difference/relativechange、同期间同单位same-metric ratio；暂无跨metric比例定义授权，不因为单位相同随便比较不同指标。零分母null/WARN、负分母/空/输入WARN透传，result hash/input hashes/计划/质量check receipt后发布backend结果。纯描述性非因果，不能平均不可加指标或默填缺key。
- 新Web入口在已有成功SDK/明确period结果旁渐进披露“比较已有结果”，只用户主动查看本会话task列表/选另一结果/计算顺序/核验→另确认。普通提问/黑白主题/历史/顶部pipeline/正文结果不撤回；没有JSON/SQL表单或假的model动作。无可比数据清楚提示先另完成获批准查询；失败保留输入、UNKNOWN通信保留requestID/状态复核，不自动重复SQL。合并质量与来源/限制/回执可折叠，刷新不保存row到浏览器历史。当前S4入口人工选择，与SDK自主多结果执行不同，必须如实标明。
- Schema由Pydantic/OpenAPI真源生成、前端openapi-typescript更新（相对项目路径），不手改api.generated。旧API contracts新增兼容路径，不重置M01/M02/M04-A/M03原有限验收；新增UI低风险影响与本轮types/frontend+独立真实UI检查记录，不冒称生产升级或默认新运行已加载。
- 17新merge service tests+31old arithmetic共48passed，2前端静态/类型passed；6独立真实React/临时FastAPI/MCP合成UI checks passed（真实取数已有两明确period→注册plan→确认→总11325真实后端结果），不是公司数据、真实模型或user研究。浏览器临时API/Vite/Chrome自有fixture全部停止，默认8000/5173没有操作。曾遇strict tuple与FastAPI解析JSON list边界/绝对Unicode schema path/fixtureReactDOM default/randomVite origin转发，分别修具体接口JSON数组转换或测试/生成路径，不放松origin/权限gate；失败保留。
- D084用户要求推进至M04实际确认门禁，原S1-S4本机scope继续推进，不授予真实Claude模型Key、预算reset、新数据权限/依赖/hosttool/默认服务加载/部署/Git或user验收。**整个M04仍DO/not_verified，SDK自主多结果task/merge工具桥、真实网关默认运行/真实业务体验以及完整V2/真实calendarcutoffenum/非UTC执行尚未完成**。不以当前人工复用UI当它们已完成；下步须补对应集成/实际确认，不能因user说“推进完”自动closed。


### 2026-11-06 S4已有结果复用最终CHECK与M04结案事实
975后端/25前端/types/build/pip/source-stability通过，`project-control/modules/M04/evidence/20261106T023151Z/results.json`，fingerprint `e46d0a54825d540259a4c72483d093e996ea6689314ac113d4a4683ac6c18c1d`；17新工件任务+31算术金标准在后端内，6实际React/临时API/MCP UI checks passed。首旧上传预检fail有效历史保留，18受影响重跑与完整重跑通过，间歇根因仍未知。局部S4已有工件人工复用完成，不是SDK自主多结果规划/工具桥或整个M04验收；m04-s4-tasks/m04-s4-merge整体仍not_run。真实provider/defaultlatest/用户体验/模块audit/userdelivery需要用户安全配置/确认，未自动收费/重启/读默认数据。后继仍补自主多工件取数协调与明确真实验收范围，不删除required或悄悄有限scope关闭M04。

## 2026-11-06 SDK自主选择已有工件与合并桥（有限S4推进）

- 新Web-only固定list_existing_artifacts/propose_existing_merge工具：模型只选择同owner/conversation/当前semantic/source中已成功SDK查询的2–3taskIDs与已批准operation，不接收result rows/owner/权限/path；不读取全局历史，不开放JOIN/Python/宿主工具或生成新数据查询。Skill1.0.9、Web MCP1.0.4指导已有工件路由与另行确认。
- parent通过workspace_assets_v1固定单飞请求/response/status文件桥处理，沿用16KiB/最多20请求以及原task tools/turns/tokens/wall limits。严格协议/请求ID/binding/status/完整QA发布回执，不接受未知extra fields；错task/越权/无QA/过期拒绝。server实际_merge_tasks从原成功task注册/查工件，模型只见ID/已确认period/dimension/质量合同，**不见values/完整rows**。
- 模型选择后parent构造现有serial≤4node TaskPlan/核完整metric/单位/grain/coverage/ACL，AgentTask新增merge_task_id等待用户。SQL confirm接口不能批准merge；用户必须在合并panel明确confirm_merge。原merge_service再次live元数据/当前授权/取消/原result/plan再核后计算QA并出版，runner只收到receipt_id/quality/PUBLISHED，不回行数据。
- SDK调用保持等待合并状态；完成后runner返回MERGED和receipt/modelusage绑定，parent复读权威MergeTask+QA/plan/result hash，不信模型生成数值。AgentTask.merged_result服务端呈现，sql_executed=false/原result=None；业务pipeline和panel明确“已有工件合并、未执行新SQL”。撤回input授权后读取AgentTask或列表同样expire/清merged_result，不继续显示旧成功数据。
- 当前query plan已形成/确认或submitted不能切merge规避原确认；merge请求拒绝后parent禁旧SQL确认绕路；等待取消/进程结束/超时收回未确认merge任务，已执行/UNKNOWN不重提。已成功merge后backend禁新的semantic route/query再plan，不让一个模型调用做额外业务取数。
- 实際SDK CLI+假Messages+真实合成MCP原input工件：模型列两已有period→选sum→server依赖/ACL核→用户merge确认→QA/回执→parent merged rows全链，取消/撤权分支通过。初配置补丁误替value.get逗号导致runner在step0失败，修精确参数解析；未增timeout/放松SDK或业务权限，失败诊断保留。5首bridgetests pass31.69秒，扩展context/mode/unknownID/已有query不可切换等合同后全回归在跑；40中间SDK+gate+原SDK专项pass81.26秒，3前端/type/schema生成pass。
- **有限范围**：本轮模型自主选择已有数据工件和一个批准merge operation，server据此派生固定input→merge DAG；不是模型自行产生新SQL/多个取数子任务，也不是任意多层DAG或S4全部新查询预算协调。新数据需求仍原query主干各自explicit同意/确认，费用/多任务成本需要原总预算与用户许可，不从merge成功推导。图表S4-A2单独标此桥，S4-A新data queryDAG和全S4-B适配仍保留未完成。
- 无真实模型API/默认新运行加载/数据源账本/host认证/保密原图PDF公司案例私有定位访问，不安装或部署/Gitpush；该新tool不自签资产/权限或自动userdelivery。M04仍DO/not_verified，最终scope audit与真实用户复测门禁不撤销。


### 2026-11-06 SDK已有工件桥最终CHECK
983后端（8new assetbridge测试）/26前端/types/build/pip/source-stability全部pass，`project-control/modules/M04/evidence/20261106T025759Z/results.json`，fingerprint `014facad6544069a4a9208cff975a2b6cda4b92475672fd81b3ce32fc0fb7ff9`；7真实React/SDKCLI/临时API/fakeMessages/合成MCP UIchecks通过。模型自主选已有工件/operation→parentTaskPlan/ACL→用户明确合并confirm→QA/receiptpublication→parent权威rows呈现，无新SQL和row数据回模型；Skill1.0.9/WebMCP1.0.4，取消/撤权/无QA/错binding/已有SQL不可切换拒绝。有限S4-A2 self_review完成，newdata多查询DAG/预算协调/完整S4及M04真实验收仍未完成，不能抹除required/failed/not_run。下步新queryDAG需遵守budget/user数据与执行确认，不自动多模型费用/权限/hosttools；defaultlatest/realClaude/enterpriseauthorities/生产MVP仍not_run，无部署/默认重启/commit/push。

## 2026-11-06 新数据多查询协调核心（S4-A3，仍非完整SDK预算桥）

- `query_batch.py`提供严格BatchProposal/QueryChild/BatchConfirm/BatchTask与SDK服务持有的内部QueryBatchCoordinator。提案只含2–3批准metric/time/grain维度query及其全体输出的merge顺序和固定operation，必须合并inputs精确对应queryIDs，禁止循环/未知依赖/重复ID或多余权限字段。当前DAG明确是2–3独立query→一merge，共≤4node、serial；不假设支持任意多层图/跨源JOIN/Python/并行Agent。
- parent已有S1 currentowner/model/semantic/source/schema/明确egress同意及批准UTC日历/固定aware reference/cutoff evidence；每query只该source中的canonical完整metric/批准grain字段，模型不能给newSQL/自签reference/时区/cutoff/权限。无关键槽位/真实已批准calendar拒绝而不猜默认值；有效相同slice重复query拒绝，单一查询可解决时不拆成重复任务。日期仍由S2确定性解析、原AggregateRequest/SQL AST编译验证。
- 协调器内部caller必须给**实际**remaining_tool_calls/remaining_metadata_calls/remaining_wall_seconds快照，strict int与原20tools/6metadata/600s边界，预检整个计划需要3calls每query+1merge；不根据IPC计数猜实际SDK预算，不扩预算/重新调用model/预留费用。原parent一个SDK任务的8单位D053已存在；子query不新增model/预算。**SDK活跃模型循环未获当前适配时拒绝并行运行；本轮新core只在暂停/结束的内部受控测试runner下检查，真实模型预算快照和工具IPC/确认UI尚未实现**。
- 用户明确batch hash/generation/精确boolean确认才读新数据；当前只内部服务调用，无public新queryAPI/SDKtool/UI。执行前/每child提交前/取回后/merge前重核parent授权和TaskPlan/request/authorityhash。actual MCP aggregate_metadata→submit_aggregate→aggregate_result串行，新计划/schema/unit/grain/resultcolumns/完整QA检查后才用真实结果构建backend asset、覆盖/分母merge QA、新planhash/inputreceipt/resultHash发布。提案阶段只做空值结构兼容性校验（不返回数据、假执行结果或假QA收据）；确认前没有query submission。
- 每次submit之前固定保存child幂等UUID并标submitted，响应丢失后保留UUID/receipt evidence并UNKNOWN；confirmed同hash成功幂等，但任何child已提交后不能新request绕路重跑。取消/撤权/时间或scope改变不继续第二query；QA确定失败即便AnyIO ExceptionGroup封装也保留FAILED，不洗成成功或降级重提。仅bounded同质fixed PublicError group保留代码，混合传输或未知错误仍UNKNOWN，原始异常不回用户。
- batch占用parent防旧单query confirmation/slot/merge旁路，parentcancel根据已提交child状态返回UNKNOWN或CANCELLED；关闭服务仅取消自己pending/active batch和拥有MCP任务，不触默认服务/外部PID。原S1execution_enabled=false代表不扩大SQL或model授权，batch显式确认精确批准当前read-only请求，不拿schemaflag当executionreceipt。
- 30专项已通过后新增pending ownedclose probe，最终全回归执行中。实际自有MCP两query/逐项QA→合并11325的合成金标准、trustedbudget/canonical/calendar/taskplan变更、scope拒绝、丢回执实际执行后停止、撤权间隔停止第二query、QAunit篡改保留/幂等/epoch/重复slice等覆盖。初strictTaskPlan异常未转fixedcode和AnyIOQAgroup分类失败修实现，不删安全断言/不放宽timeout。新test的modelrunner禁用且用明确syntheticbudget快照，不能叫真实SDK新query工具桥已验证。
- 工程图新增S4-A3协调核心，原S4-A更名SDK模型多查询预算桥/完整用户路径，核心证据通过才能局部green，全S4B/M04仍待实SDKcaller预算桥/用户路径/真实环境与delivery；不不断把未完成整体重定义完成。旧业务UI/黑白theme/history/实际pipeline不改，本轮无新模型prompt/Skill/body/version或生成API改动。
- 无真实模型/费用/依赖/数据权限/hosttools/默认来源账本/保密原图PDF公司案例私有定位hostKey读取/默认重启/部署/commitpush。D070/已验收范围/D053不reset，parent真实provider/defaultlatest/enterprisecalendarcutoffenum/非UTCadapter/production/MVP/user验收仍not_run。

### 后继实际SDK模型循环/预算与确认桥
剩余关键是**真实SDKcaller提供当前剩余budget而不是任意提案参数**，固定版本MCP工具将结构BatchProposal传parent、等待batch-userconfirmation并在同modelinvocation共享budget/原wallclock/route与Skillreceipt。外发仍问题与必要合同不含row/history，child结果只backend入merge，SDK拿receipt；当前active-model拒绝只是防无预算并行，工具适配完成后才能在server专属受控暂停点调用core。先actualCLI/fakeMessages/syntheticMCP整条拒绝/取消/两个queryQA→mergepublication/前端确认检查，不自动真实模型费用或默认source扩权；parent权限不由model签名。真实userWeb验证/newKey/currentD053额度与userdelivery仍独立批准点。


### 2026-11-06 新数据协调核心最终CHECK
1014后端（31新增协调核心tests）/26前端/types/build/pip/source-stability通过，`project-control/modules/M04/evidence/20261106T032913Z/results.json`，fingerprint `1aed7b0cb5df80b861e741d5a0f572e02c673287966ce9af60d72570229401ad`。actualMCP两项newquery/逐项授权版本/QA/merge回执、UNKNOWN保UUID/停止第二query、未确认/QA失败/metadata预算/close等验证；新tests模型runner禁用且trustedsynthetic剩余budget快照，不冒称完整SDKmodel多querycaller桥。S4-A3局部self_review完成，SDK预算快照与独立确认工具/UI/S4全链/真实模型/defaultlatest/生产MVP仍not_run，M04DO/not_verified未验收。下一步在同SDKgovernedtoolpause由实际budget对象提供剩余量/时限→parent内部协调器→userconfirm→childMCP/QA/merge→原receipt发布，禁止无可信预算并行或猜amount/hosttools。

## 2026-11-06 S4-A/B真实SDK多查询预算桥（本机合成验证中）

- 新Web-only固定`propose_query_batch(slots)`：model schema只含2–3已批准metric/grain/time query IDs和精确merge_inputs/固定operation，不允许budget/owner/deadline/path/rows/权限。工具handler从**实际SdkBudget**读取已消耗tool/meta/model计数，并绑定parent原S1scope/Skillhash/原始modeldeadline，形成workspace_batch_v1严格snapshot；SDK在该工具调用中等待，不会同时调用其他model/tool。
- parent验证packet协议/UUID/taskbinding/Skillhash/scopehash/finite原deadline，deadline不得晚于server原任务；工具消息固定在server产生runtime，16KiB/单次批次、只暂停点允许core越过“活跃model拒绝”gate。该runtime为受控父任务/隔离runner的内部IPC，不接受browser同名授权对象。Snapshot字段不能作为model输入被传递；剩余20tool/6metadata/600wall预算来自实际counter而不是IPC计数或模型猜测。
- 使用原QueryBatchCoordinator：currentS1owner/model/semantic/source/schema/明确egress同意、可信已批准UTCcalendarcutoff、fullcanonicalmetric和grain、2–3query+1merge max4serialTaskPlan校验，整个pipeline资源一次预检。用户在**独立多查询计划panel**逐项核对指标/期间/unit与merge_inputs顺序并精确boolean confirm整个hash/generation后，才实际MCP逐query metadata/submit/result→各QA→mergeQA/receipt。原singlequeryconfirm拒绝，不改变D0538unit一次SDK任务预留、子query无新model调用或额外reserve。
- Core记录真实tools/meta计数，bridge将计数回SdkBudget，防后续模型再花原余额；所有childUUID在submit前留存、UNKNOWN不重试/重建batch或新key；撤权/取消/QA错误停止后继，不洗成成功。SDK回receiptID/quality/PUBLISHED不回values/rows；parent校验modelusage/modelref/configversion/binding/batchID后从原core读权威batch_result，未核验模型response不能发布。
- 所有newquery仍受原AST/单源/currentSchema/metric/time授权，缺已批准日历/截止或counter不足明确deny，不用host当前日历/样本推总体；资源共享不表示允许newfees/额外providers。modelplan要求独立query依赖→merge，无任意循环DAG/JOIN/Python/多Agent。当前max3query与simplearithmetic范围，不冒称任意复杂分析/enterprise生产身份。
- AgentTask新增batch_task_id/batch_result，独立querybatchpanel显示中文状态、每项实际canonical范围和merge_order，显式checkbox/planhash变化清确认、状态只读/未知结果保留任务。原主题/history/pipeline/业务会话不撤回，singlequeryconfirmation不会显示在batch；结果合并table为backendQA回执数值，rows不入历史localStorage。schemas从Pydantic生成/api.generated自动导出，未手改generatedtypes。
- 初actualSDKCLI/fakeMessages/真实MCP6tests通过35.43秒：budgettoolpause→userwholeplanconfirm→2actualqueryQA→merge11325receipt、cancel/revoke/missingcalendar和schema禁modelgrant/fixturemode，原counter初Skill+proposal真实2/metadata0、最终共享9toolcalls，一次8unitmodelreserve。较广bridge/core38中间tests pass118.88秒后补order/lostreceipt边界；最终完整源冻结回归进行中。前端新增1静态/typepass，实际React/API/CLI/MCP UI另跑，不取代realuserresearch。
- Current budget snapshot只在固定trustedtoolhandler生成，model不能给posebudget；parent原security不靠SKILL/prompts/hooks，也无SDKhosttool开启。Skill1.0.10/MCPWeb1.0.5，仅server配置/固定scope和Webmode开放。任务超时/结束将pending/执行中batchcancel，submitted结果不明保留而非runnerfail后继续；授权撤回read/get/list都清旧batchrows，父模型terminal未成功不可继续query。
- 下一步CHECK通过后S4-A/B有限本机链路记录；整个M04仍需要真实provider/latestWeb体验/已授权calendar或enum/source及当前费用/Key/userdelivery实际确认，productionMVP/完整enterpriseV2非本轮范围。无默认sourceledger/hostauth/原图PDF公司信息私有定位读取，无真实model费用/安装/host权限/默认重启/部署/commitpush，D070/验收/D053不reset保持。

### 2026-11-06 SDK多工具块预算并发保护
SDK可同消息多个tool_use，因此pause期间预算“没有其他工具执行”必须代码强制，不能仅凭SDK交互习惯推断。当前全部治理MCP handlers经backend同一asyncio单飞锁包裹，正在batch wait/execute时其他治理工具排队，预算只在该handler获得锁后扣；batch回归计数后后继tool才检查余量/状态。内置Skill PreToolUse若锁占用则拒绝并行加载，不开放hosttools。新增并发两toolblock专项通过，证明batchpause期间第二工具未消耗snapshot预算，release后按最新预算执行。没有放宽querycancel/expiry/权限/计数，锁作用同一backend，不跨用户/多Agent。该补丁要求再次源稳定总回归，旧正在跑的manifest变动不得当最终证据。


### 2026-11-06 SDK多查询预算桥最终CHECK/真实复测门禁
1023后端（9new SDKbatch tests含multipleToolUse预算单飞）/27前端/types/build/pip/source-stabilitypass，`project-control/modules/M04/evidence/20261106T062902Z/results.json`，fingerprint `ca17f462058028b545c86ae6d018931035b6c2c0fd39793aec465b80959d953a`；8实际React/SDKCLI/temporaryAPI/fakeMessages/ownedMCP UIchecks通过。parentcanonicalUTC/当前S1、固定handleractual预算、明确wholeplanconfirm→2–3serialqueries各QA→mergepublication与counter回SDK实测，row不回model、额外SDKcall/reservation0。lazyMCP/DuckDB恢复optionaldisabledstartup兼容；oldExcel/merge间歇失败历史未删，根因未证实且单项/最终完整回归通过。S1-S4最小单源本机软件范围达到CHECK，但M04真实provider/Claude/defaultlatest体验/audit/userdelivery/enterpriseauthorities/RAG/nonUTC/productionMVP仍not_run。下一步D085确认是否由用户手动加载新版、安全配置专用模型并核实D053预算/来源后真实Web复测；不自动收费/重启/读默认源/安装/部署Git，也不通过finite_scope偷偷关闭module。

## 2026-11-10 D086 QF-UI/QF-ROUTE 最小兼容切片（本机实现，CHECK证据见本轮evidence）

落实`QUESTION_FIRST_ATTACHMENTS_PLAN.md`前两行切片；QF-KNOWLEDGE/ATTACH本轮仅冻结为pending合同，不装RAG/新引擎/扩权限。

- **合同**（agent_contracts.py）：`AgentRequest.semantic_version_id/selected_source_refs`改为可选（必须成对提供，预选合同不破坏）；`AgentTask`新增`CONSULTED`相位、`intent`（data_query/consulting/analysis/attribution，仅观测分类不是授权）与`consultation`发现回执字段；legacy引擎对无预选请求显式422 `AGENT_SEMANTIC_REQUIRED`。
- **QF-ROUTE服务端**（sdk_web_service）：无预选时从SemanticStore/SourceStore冻结owner授权发现scope（≤8条已发布+启用+local_file语义条目，仅元数据）；按scope计算binding_hash；runner配置新增`scope/question_first`（严格校验条目字段/数量/指纹/数据库）；子进程只上报绑定ID，服务端`_bind_record_semantic`用自家store重解析核对state/revision/fingerprint/source版本后才采纳并组装S1 bundle，不匹配即EXPIRED。未绑定期间binding校验跳过语义检查（无执行门可过），batch/asset/slot桥统一403 `SDK_SCOPE_UNBOUND`要求先经propose_metric_query绑定。
- **QF-ROUTE后端工具**（sdk_agent_backend）：backend统一持catalog（预选=单条目已绑定；首问=多条目discovery）；`search_semantics`全目录检索并返回`catalog_metrics`；metadata/tables/fields按目录表解析；`propose_metric_query/load_topic_sql_template`经`_bind_entry`绑定唯一口径后走原_set_plan/AST/确认/QA/receipt门禁；新增`finish_consultation(route_receipt,intent)`：需Skill+route、无执行计划冲突，产出含semantic版本证据的consult回执，不伪造QueryReceipt。MCP服务器版本升1.1.x。Skill 1.0.11（首问路由：取数/咨询/分析归因分类，咨询合法终态，分析未实现明说），runner system prompt同步，usage回执门禁保留。
- **QF-UI**（apps/web）：删除composer“问数口径”下拉与右栏来源勾选列表（含相关state/轮询）；任务提交仅问题+模型+外发同意；右栏改为实际来源/附件/产物只读投影（plan表/口径版本/咨询引用/结果回执），AgentTaskCard新增CONSULTED标签与咨询报告（未执行SQL、发现回执非QueryReceipt）；横幅/欢迎/同意文案改首问表述。openapi.json与api.generated.ts由真源重新生成。
- **测试**：新增test_question_first.py 9项（合同成对、legacy拒绝、首问E2E绑定+确认+发布11325、咨询CONSULTED无SQL、空目录咨询、篡改咨询回执拒绝、backend目录/绑定/桥拒绝、finish_consultation守卫、runner scope配置门）；FakeGateway加consult脚本；capability gate真实CLI版本断言升1.0.11；浏览器fixture改SDK引擎+脚本化loopback网关（首问L1全链），remote-onboarding两用例改首问（legacy incomplete经API边界注入预选保持旧合同可测），agent-conversation增第三问CONSULTED断言，workspace右栏区块名同步。
- **边界**：真实模型未调用（fake gateway/合成MCP）；QF-KNOWLEDGE（KnowledgeQuery/KnowledgeEvidence/KnowledgeLookupReceipt/KnowledgeProvider端口名冻结于计划）与QF-ATTACH未实现；SDK_PUBLICATION_MISSING根因未复核，不自动重试收费；D053不reset；无安装/新权限/默认服务重启/部署/commit/push。已知限制：个人API/非SDK模型走legacy引擎需预选口径，UI已无该控件，该组合得到明确422提示，待后续处理。
- **发现期外发范围**：无预选时模型可见授权目录的指标名/定义、表名与字段元数据（无行、无历史、无私有路径），这是探索所必需且沿既有metadata工具合同；比预选单口径更宽，真实复测时需按此告知用户。
- **同名指标**：跨语义包重复metric id时按目录顺序（新发布优先）确定性绑定；确认面板展示实际表/口径，用户可拒绝。不静默换源，但模型无法在propose时指定semantic_version_id（后续可加）。
- **残余风险（未修）**：咨询回执校验的是任务开始时冻结的语义版本号；若咨询答复生成期间该语义被禁用/撤权，已生成的无SQL答复不回滚（无业务数值、无SQL、下次提问重新冻结scope）。取数路径不受影响（确认/发布前仍做live重核）。若需严格撤销追溯，后续在`get()`对CONSULTED做read-time失效。

## 2026-11-12 D053估算预算上限扩展（用户批准 D-M04-BUDGET-EXTEND-091）
用户明确选择 A：估算campaign从15 USD/60 units扩到20 USD/80 units，保留现有预留，不reset。
- `model_budget.py`：`TARGET=20`、`MAX_REQUESTS=80`、campaign版本2；打开旧库时先校验60条以内记录的一致性，再在同一事务内把`(1,1,25,60)`迁移为`(1,2,25,80)`，失败回滚；已有60条预留不删除、不退款。
- `model_routes.py`：预算用尽时`test_available/stream_available`仍为false，`next_action`明确说明已用尽并要求用户决定是否扩展，不再显示“可点击最小模型测试”。
- UI：预算文案使用实际`max_requests/target_usd`；预算耗尽时状态标签改为“估算预算已用尽，需决定是否扩展”，避免隐藏按钮却显示可测试。
- 证据`20261112T-budget-extension`：预算专项17 passed、前端27 passed、types/build/pip通过。完整回归、真实模型测试与首问/咨询复测仍需用户重启加载并显式同意；不自动调用、不自动reset、不扩数据权限。

## 2026-11-16 DeepSeek官方Anthropic端点SDK allowlist（D-M04-NEXT-094 A）
用户批准新增精确base `https://api.deepseek.com/anthropic`（完整端点 `/anthropic/v1/messages`，模型 `deepseek-flash`，Bearer/x-api-key），用于个人DeepSeek官方账户跑首问/咨询；不扩展任意公网地址。
- `sdk_agent_runner.py`：新增`APPROVED_SDK_BASE_URLS`（公司AI Plan base + DeepSeek官方Anthropic base）；保留`APPROVED_SDK_BASE_URL`兼容；`web_catalog`非loopback仅接受集合内base，`real_gateway_experiment`仍只限公司base。
- `sdk_web_service._eligible`：endpoint必须等于任一approved base + `/v1/messages`；模型仍拒绝网关版本别名；其他SSRF/工具/预算/确认/QA/回执门禁不变。
- 测试：新增`test_deepseek_official_anthropic_base_is_approved_for_sdk`、`test_sdk_eligibility_accepts_only_approved_anthropic_bases`；预算扩展后的耗尽阈值测试同步更新（53→73、59→79）。
- 边界：仅精确端点/模型；真实首问由用户重启后配置自定义Anthropic Messages端点、x-api-key/Bearer Key并显式测试/启用；只用合成/非敏感数据；不自动重试、不扩数据权限、D053不reset。官方文档确认`deepseek-flash`为当前模型名，Anthropic base为`https://api.deepseek.com/anthropic`。
