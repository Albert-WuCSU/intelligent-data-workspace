# 2026-11-10 D086 QF-UI/QF-ROUTE本机实现与当前源两轮检查（revision259）

## 当前状态
- 当前模块 M04 / M04-C02-SDK：active / DO / not_verified，audit not_run，未实际用户delivery；6文件源码漂移已由当前源套件覆盖，needs_recheck解除。
- M01、M02、M04-A、M03保持已验收的有限本机范围；不表示生产认证、全量RAG或企业语义完成。
- D086四项中QF-UI、QF-ROUTE已本机实现；同一fingerprint的两轮检查覆盖了全部套件，但没有单次六项全绿：A轮 backend 1031/1032 + browser 45/45；B轮 backend 1032/1032 + browser 44/45。frontend 27/27、types/build/pip两轮均过。两个失败均为测试基础设施间歇（batch-confirm rows竞态、Playwright route.fulfill already-handled），根因未证实。证据M04-QF-UI-ROUTE-FULL-A/B。QF-KNOWLEDGE、QF-ATTACH仍pending（端口名已冻结）。
- 真实模型未运行（fake gateway/合成MCP）；已知限制：个人API/非SDK模型走legacy需预选口径，UI无该控件得422提示。

## 本轮实现要点
- 合同：AgentRequest预选可选化（成对校验，预选合同不破坏）；AgentTask新增CONSULTED相位/intent/consultation发现回执；legacy无预选显式422 AGENT_SEMANTIC_REQUIRED。
- 服务端：无预选冻结owner授权发现scope（≤8条已发布+启用+local_file，仅元数据）；runner配置scope/question_first严格校验；子进程只报绑定ID，服务端_bind_record_semantic用自家store重解析核对state/revision/fingerprint/source版本后采纳，不匹配即EXPIRED；未绑定期间batch/asset/slot桥统一SDK_SCOPE_UNBOUND拒绝。
- 工具：backend统一catalog（预选=单条目，首问=discovery）；search_semantics全目录+catalog_metrics；propose经_bind_entry绑定后走原门禁；finish_consultation(route,intent)产出semantic版本证据回执；MCP版本1.1.x；Skill 1.0.11+runner prompt首问路由。
- UI：删除口径下拉/选源勾选/相关轮询；提交仅问题+模型+同意；右栏WorkbenchPanel只读投影实际来源/附件/咨询/结果；AgentTaskCard咨询报告与CONSULTED渲染；openapi/api.generated真源重生成。
- 测试：test_question_first.py 9项（合同/legacy拒绝/首问E2E绑定+确认+11325/咨询CONSULTED/空目录/篡改回执拒绝/后端目录与桥拒绝/守卫/配置门）；浏览器fixture改SDK引擎+脚本网关，3个规格按首问重写（legacy incomplete经API边界注入预选保持旧合同可测）。

## 检查与已知问题
- 检查迭代历史保留：首轮1031过/1失败（batch-confirm rows空）；次轮资产桥同族间歇MERGE_TASK_EXPIRED单跑3/3通过；浏览器迭代修复五处（fixture网关values、incomplete端点合同、旧JOIN断言、主走查预算、重复确认回执形状）。2026-11-10当前源两轮检查：A轮 1031/1032+browser 45/45；B轮 1032/1032+browser 44/45（route.fulfill竞态）；无单次六项全绿，两个失败均为测试基础设施间歇，根因未证实。单测复跑confirm 2/2通过，但不再据此宣称全绿。
- handoff标记的35个drift-stale测试未逐个改写；当前源两轮套件覆盖同一fingerprint，但无单次全绿，stale历史保留并由新证据A/B覆盖范围。
- SDK_PUBLICATION_MISSING用户报告根因仍未复核；D053不reset；无新费用/安装/权限/默认服务重启/部署/commit/push。

## 下一步（用户已选择 A）
- 用户选择 A：本人手动停止并重启本机服务加载新版（不自动重启），在页面显式选择模型并同意外发/费用后，真实复测首问（无口径/来源预选）与咨询（CONSULTED、无SQL/QueryReceipt）路径；记录实际task ID/阶段/回执或失败码，不自动重试收费调用或SDK_PUBLICATION_MISSING，D053不reset。
- 复测前可顺手再跑一次干净完整检查；当前两轮检查无单次六项全绿（测试基础设施间歇，根因未证实）。M04模块audit与用户delivery待真实体验后进行；四QF仅前两项done，不以本机通过宣告验收。
- 2026-11-12 真实模型测试返回 `MODEL_ACCESS_DENIED`（上游HTTP 403，request `d36988d0-dfee-4972-ae7d-1516fcd751f4`，无诊断正文/无SQL）。当前AI Plan预设为 `coding-plan/v1/messages` + Bearer + `deepseek-v4.1-flash`。用户选择先确认Key权限（D-M04-KEY-VERIFY-092）；确认前不再测试/重试/切换路径。预算63/80、估算$15.75、剩余约$4.25，不reset。
- 2026-11-16 用户选择用个人 DeepSeek 官方账户只做模型连接测试（D-M04-DEEPSEEK-OFFICIAL-093 A）：厂商DeepSeek官方、OpenAI兼容 `https://api.deepseek.com/chat/completions`、模型 `deepseek-flash`、Bearer专用Key；不加入SDK allowlist，不改变首问路由。个人API首问仍走legacy，无预选口径会422，这是已知限制；模型连接测试成功不等于业务路径可用。预算63/80不reset。
- 2026-11-16 DeepSeek官方模型连接测试成功并已启用：`generation_verified=true`、`catalog_enabled=true`，模型 `deepseek-flash`；预算65/80、估算$16.25、剩余约$3.75。个人API首问仍会422；等待D-M04-NEXT-094选择：A 加DeepSeek官方Anthropic端点到SDK allowlist跑首问/B 继续QF合同/C 先排查公司AI Plan Key 403。

---

以下为历史，不覆盖当前progress。

# 2026-11-10 项目进度与新窗口交接（revision258）

## 当前状态
- 当前模块 M04 / M04-C02-SDK：needs_recheck / DO / not_verified，audit not_run，未实际用户delivery。
- M01、M02、M04-A、M03保持已验收的有限本机范围；不表示生产认证、全量RAG或企业语义完成。
- D086四项QF-UI、QF-ROUTE、QF-KNOWLEDGE、QF-ATTACH仍pending；没有新增实现/验收证据。
- 本轮仅进度交接、只读源码hash核查和双图重生成；未产品测试、读默认配置/账本/运行日志、模型调用、安装、重启、部署或Git推送。

## 已完成与历史证据
- S1请求/上下文/计划绑定，S2确定性时间槽位，S3能力/Skill版本路由，S4有界查询/工件合并与确认桥已有有限本机实现。
- 20261106源稳定回归1023后端/27前端/types/build/pip，以及8项合成SDK/React/MCP UI为历史检查，不能当当前源码通过。
- D086已更新规划、PRD和R-U33/34/35；业务直接提问，Agent探索、必要时确认口径，自主选择授权来源。右栏是实际证据，不是选择器。咨询/分析/归因需分流，附件是任务材料。
- D089独立免Key静态合成Demo与README已公开发布；18离线场景/11portfolio/7公开浏览器检查通过的时点为2026-11-06，本轮未联网重新验证。

## 重要：本轮发现的源码漂移
- `services/api/src/data_workspace/agent_contracts.py`
- `services/api/src/data_workspace/agent_service.py`
- `services/api/src/data_workspace/sdk_agent_backend.py`
- `services/api/src/data_workspace/sdk_agent_runner.py`
- `services/api/src/data_workspace/sdk_s1_context.py`
- `services/api/src/data_workspace/sdk_web_service.py`

以上6个文件不同于冻结回归hash。仅确认文件变更，尚未解释改动来源/完整意图，不假设新功能已完成，不撤销用户已有工作。不覆盖、reset或盲目回退。
- 具体hash和受影响测试见 `modules/M04/evidence/20261110-handoff-source-review/results.json`。
- 受影响passed测试已改stale，并保留previous_status与旧evidence；其他历史测试未凭空删改。需要先查改动、再补验。
- 本机图按当前证据降级；公网图仍为此前发布快照rev256，未自动更新。

## 下一步执行顺序
1. 读取上述源码漂移清单，核对现有差异/合同与测试；无必要不回退、不重做。不以未更新账本的代码存在为完成证据。
2. 恢复/验证当前绑定、SDK工具与合同兼容性；后端合同变化按DEVELOPMENT生成OpenAPI/TS并跑相关测试，完整回归另记录真实结果，旧失败保留。
3. 实施真实QF-UI/QF-ROUTE最小垂直链路：输入自然语言即可开始授权发现；移除默认口径/选源UI并同步解除后端预选依赖，模型探索/必要澄清/自主选源/实际QA与回执仍受服务端门禁。保留黑白主题、历史、连续正文、真实pipeline与折叠技术证据。
4. 区分咨询/发现与查询终态：仅列指标/解释口径不必执行SQL，不造QueryReceipt；用户报告SDK_PUBLICATION_MISSING根因尚未日志确认，不自动重复收费调用。
5. 后继做知识provider授权/版本/引用及not_configured合同，以及聊天任务附件/全部受支持结构文件临时表治理接口；6000ID必须全量过滤，不能用前100行代替。真实RAG/新依赖/执行平台/跨源JOIN/生命周期变化仍需对应审批和测试。

## GitHub与Demo范围
- 项目：https://github.com/Albert-WuCSU/intelligent-data-workspace
- Demo：https://albert-wucsu.github.io/intelligent-data-workspace/demo/
- 进度：https://albert-wucsu.github.io/intelligent-data-workspace/portfolio/progress.html
- 本地HEAD：5b55c26be472b177da956050c766afae4e4f5bc3；gh-pages历史发布：a9d09368fae0ffd5866c34061212d98e36f918f5。本轮未查远端refs或服务可达性，11月6日release-receipt已有核对证据。
- main此前只同步D086设计与投递README/静态demo/脱敏portfolio，不含完整本机S1-S4改动、测试证据和最新progress。不要用远端旧状态覆盖本机；已有大量未提交文件，暂存区本轮只读检查为空。
- Demo清晰标记预置场景/合成数据/浏览器计算，不调用真实模型或仓库、不读访客文件；它演示D086目标设计，不是实际QF交付。公开HTML只快照，不实时读开发电脑。

## 授权与信息保护
D070 SDK＋Skills＋服务端Harness主线保持，LangGraph比较分支和历史失败不删除。D083/084仅连续推进已批准范围，不是自动验收。D089当前静态发布许可已执行，后续commit/push或公开素材更新要另获授权。D053不reset，不读取宿主认证、不以历史预算宣称现余额；真实费用/生产数据/新依赖/宿主工具/默认服务/部署不自动授权。不得读或写公司原图/PDF/业务值/私有定位到代码、Skill、fixture、RAG、模型或公开素材。真实官方Claude、默认最新运行验证、企业日历/RAG/完整临时表/生产/MVP保持待验证或not_run。

## 新窗口第一句
见 `NEW_WINDOW_PROMPT.md`。优先从本机validprogress恢复，先补当前源码复核，再D086，不把合成静态站当真实Agent完成。

---
以下历史仅供追溯，不覆盖上方最新状态。

# 2026-11-06 D089：公开合成 Demo 已验证上线（revision257）

- Demo：https://albert-wucsu.github.io/intelligent-data-workspace/demo/
- 交互进度：https://albert-wucsu.github.io/intelligent-data-workspace/portfolio/progress.html
- main `5b55c26be472b177da956050c766afae4e4f5bc3` / gh-pages `a9d09368fae0ffd5866c34061212d98e36f918f5` 推送且ls-remote核对一致；Pages built，全新无登录浏览器7项passed，离线场景18项/portfolio11项passed。
- 只展示预置合成场景/本地样本计算/设计交互与脱敏进度，不连接真实模型或仓库、不读访客文件；快照rev256，不实时读取开发电脑。
- 本机真实源/完整进度未推送。M04 DO/not_verified及QF四步pending保持；静态Demo没有完成真实QF/RAG/临时表/用户验收/生产MVP。下一步回D086 QF-UI/ROUTE。
- 当前发布授权已完成；后续Git/部署/费用/数据/安装/默认服务/host权限不自动授权，D053不reset。

---
以下为历史。

# 2026-11-06 D088：投递README与离线展示完成（revision255）

- README改为背景→架构→现有合成界面→荧光进度→体验方案；原创通用素材与脱敏进度HTML已生成，11离线浏览器检查/视觉自审通过。
- 在线Demo尚未实现或托管；GitHub README不能直接运行JS/iframe，先图片＋离线HTML，建议另批准静态合成引导Demo＋静态托管。真实前端build不能替代后端部署。
- 本轮未commit/push，GitHub仍为D087设计发布；无安装/模型费用/外发/默认服务启动/部署。D053不reset，产品源码/模块验收与QF pending保持。
- 说明见 `README.md`、`docs/DEMO_OPTIONS.md`。新窗口先D086 QF-UI/QF-ROUTE，不把投递视觉当真实产品验收。

---
以下为历史。

# 2026-11-06 D087：D086设计已同步 GitHub（revision254）

- main `8975d19babef77b8736efebca5168430603bd055` 已push并用ls-remote核对同SHA，仅16个人类可读规划/PRD/提示词；未提交之前S1-S4代码、完整本机状态、机器索引/双图或截图。
- 新窗口以本机validate后的progress为准，不用GitHub旧progress覆盖本机；下一步D086 QF-UI/QF-ROUTE兼容实现，M04 DO/not_verified，四项QF pending。
- 当前GitHub设计与本机实现/状态有意分范围同步；本次权限已用完，不自动后续commit/push/费用/安装/部署/重启。
- 第一条提示词见 `project-control/NEW_WINDOW_PROMPT.md`；秘密/公司信息/私有定位隔离，D053不reset。

---
以下历史不覆盖当前progress。

# 2026-11-06 D086：自然语言优先与任务附件规划（revision251）

- 用户否定默认口径和来源勾选，要求Agent探索/确认/选源及聊天附件统一临时表；已更新规划与PRD，未修改产品UI/API。
- M04回DO/not_verified，新QF-UI/ROUTE/KNOWLEDGE/ATTACH pending，旧合成CHECK保留，用户报告SDK_PUBLICATION_MISSING尚未复核根因；非用户验收。
- 下一步：`project-control/modules/M04/QUESTION_FIRST_ATTACHMENTS_PLAN.md`。默认手选要求被D086覆盖；不能按旧手动复测指南继续要求业务选口径/来源。
- D070、已验收底座、D053不reset、机密隔离及真实费用/数据/安装/服务/Git门禁保持。

---
以下历史不覆盖当前progress。

# 2026-11-06 D085-A：用户手动真实 Web 复测准备（revision250）

- 2026-11-06 D085-A用户确认“是，你给我链接和步骤”：手动真实复测指南已保存，仅文档/状态更新；未启动默认服务、读账本/Key或真实模型调用，M04 CHECK/not_verified与真实not_run/未delivery保持。本轮不重跑产品回归。
- 指南：`project-control/modules/M04/evidence/20261106T054411Z-sdk-new-query-batch/USER_REAL_WEB_RETEST_GUIDE.md`。下一步由用户按指南主动操作并反馈安全诊断字段；不要求复制业务内容。
- M04尚未整体验收；此前失败记录、源稳定回归与生产/官方Claude/V2门禁均保留。

---
以下为历史记录。

# 2026-11-06 SDK多查询预算/确认桥源稳定CHECK完成（revision249）

- M04-C02-SDK进入CHECK/not_verified，未userdelivery/audit整体验收。D070/已验收模块/D053不reset、D083/084已批准范围连续推进保持；不得自动新模型費/数据/依赖/hosttools/defaultservice/部署/Git或scope验收。
- S4完整最小batch链：Web固定propose_query_batch模型只slots，actualSDKcounter/meta/deadline/Skillhash/currentS1scope由handler生成→同一invocationpaused+治理MCP单飞锁→parentcurrentcanonicalUTC/≤4independentquery+mergeDAG/budget→独立userwholeplanconfirm→actualMCPqueries逐QA→mergepublication→counter回SDK→parent权威batch_result。额外modelcalls/reservations0、rows不回模型、singlequeryconfirm不能绕batch。
- 新Skill1.0.10/WebMCP1.0.5，strict16KiB/UUID/binding/finite-originaldeadline/metadata6/tools20/turn16，单飞锁防SDK同消息多个toolblocks在pause中花预算，Skillhook拒并行reload。缺批准calendarcutoff/唯一canonical/当前授权或资源则deny，未知执行保UUID不重提/QAFAIL保留，不假执行。
- 最终1023backend（9newbatchbridge inclsingleflight）/27frontend/type/build/pip/source-stability passed，20261106T062902Z；8actualReact/SDKCLI/temporaryAPI/fakeMessages/ownedMCP UIchecks+截图通过。自审/全ACscope门禁/修复失败manifest在20261106T054411Z-sdk-new-query-batch。
- 首1020/2fail optionalimport+oldExcel、次1021/1oldmergeexpiry与第三1022sourcechanged完整证据保留。新queryoptionalMCP/DuckDB恢复按执行lazyload，受影响18tests/原asset8tests及最终全pass；oldExcel/merge间歇根因未证实、单飞修复后新完整proofpass，不伪造长期可靠性认证。原warnings与断言保留。
- 当前可测是单源批准canonicalUTC/2–3独立query→merge、非任意nestedDAG/enterpriseidentity/JOIN/统计因果。S1-S4最小本机软件step可green，父M04仍需实际model/defaultlatest和userauditdelivery；真实Claude/enterprisecalendarcutoffenum/RAG/非UTC/生产MVP依旧not_run。
- 下一步真实人工门禁D085：是否进入用户手动加载新版、安全配置产品模型/专用Key并核实D053现预算与原source授权的Web复测。批准准备不等于自动新SDK收费、reset账本、继承host认证或公司data出域；所有实际测试仍用户主动同意，未知老任务不重提。未决定保持awaiting_decision，不称blocked/paused或closed。
- 不在聊天给Key、业务行/聚合数或SQL/保密图PDF，反馈仅安全taskID/phase/errorCode/QA与体验。默认sourceledger/hostAuth/私有定位未读；默认API未reload，临时自有UI服务已关闭，无安装/生产queries/部署/commitpush。
- 每checkpoint生成project_dashboard.py，stepproof/hashsource一致才绿、moduleuserauditdelivery才荧光；工具fixture或图表不授予真实能力。

---
以下历史不覆盖当前progress。

# 2026-11-06 新数据多查询协调核心CHECK完成（revision242）

- M04-C02-SDK仍DO/not_verified未整体验收；D070/已验收模块/D053不reset，D083/084连续推进不含新收费/data/install/hosttools/default服务/部署/Git/userdelivery。
- S4-A3内部QueryBatchCoordinator：parentcurrentS1授权/sem/source/schema/批准UTCcalendarcutoff→2–3canonical query+merge≤4serialTaskPlan→明确hash/generation/boolean batch确认→actualMCP每query元数据/submit/result/QA→安全coverage/unit/grain/metric合并→publicationreceipt。无新model调用/child预算预留，无任意SQL/JOIN/Python/多Agent。
- 调用者必须提供实际remainingtools/meta/wall快照（原20/6/600上界），不能IPC数量猜usage；activeSDKmodel尚无pause/budgetadapter时拒绝并行。当前新test停用modelrunner且trustedsynthetic预算，**不是完整SDK模型多查询工具桥/确认UI已接入**。
- 前submit先留UUID/submitted，丢回执UNKNOWN不重试/不换新request；撤权/取消/版本阻断第二query。严格planhash重新解析，已执行不能靠新batch洗失败；确定QA错误/同质ExceptionGroup保留FAILED，混合transportgroup保持UNKNOWN。close只收回自己的pending/MCPtask，原单query/assetconfirm不能绕batch。
- 最终1014backend（31newquerycoretests）/26frontend/types/build/pip/source-stabilitypassed，20261106T032913Z。新实际MCP/QA合成gold与旧SDK/React回归通过；专项30passed69.86秒后加ownedcloseprobe。self_review、初planerror/QAExceptionGroup分类修复与完整manifest在20261106T033004Z-new-query-coordinator。未删断言/增timeout，已有strictboolprobewarning如实保留。
- 下一步剩余S4-A完整SDK预算/工具/用户确认路径：实际SDKbudget对象在固定toolpause提供counter/remainingdeadline→parentcore→user明确batch确认→当前MCP子query/QA→merge/publication；SDK只拿回执不拿数据行，禁止无snapshot推断预算或额外modelfee。先actualCLI/fakeMessages/ownedMCP合成用户路径，再真实授权复测。
- 真实Claude/defaultlatest/newcontext解引用/enterprisecalendarcutoffenum/非UTC/fullS4/V2/productionMVP/userdelivery仍not_run；未读保密原图PDF公司资料私有位置/defaultdata或ledger/hostauth，未model费/install/new权限/默认重启/部署commitpush。图表A3独立检查green，SDK完整S4-A/B和LIVE仍pending，父M04未验收不荧光。
- 每checkpoint生成project_dashboard.py，图green必须test/evidenceSHA/source匹配，不用当前已有实现item全部done推moduleclose。证据命令与next_action以progress为准。

---
以下历史不覆盖当前progress。

# 2026-11-06 SDK自主选择已有工件桥CHECK完成（revision239）

- M04-C02-SDK DO/not_verified，未整体验收；D070/已验收模块/D053不reset，D083/084已批准范围持续推进但不包含新费用/数据/安装/hosttools/default服务/部署/Git或userdelivery。
- Web固定list_existing_artifacts/propose_existing_merge：模型选择当前owner/conversation/semantic/source的2–3已发布工件及批准operation，parent注册/核完整metric/time/QA/TaskPlan≤4→等待用户merge确认→live元数据/授权/覆盖/算术QA→publication；SDK只接receipt，parent权威merged_result展示sql_executed=false，不重新SQL，不发rows/全history给模型。
- Skill1.0.9/MCP1.0.4，workspace_assets_v1 strict16KiB/20request/id/binding/status/evidence，fixture/experiment禁桥。不能已有SQL确认后换merge、拒绝merge后换旧SQL绕路；取消/撤权/超时取消未确认merge、merge成功后不再新query，parentread/list撤权会清旧rows。
- 最终983backend（8new assetbridge）/26frontend/types/build/pip/source-stability passed，20261106T025759Z。7actual React/SDKCLI/temporaryAPI/fakeMessages/real syntheticMCP UIchecks+截图通过，自有servers已停；源码/自审/初config.getstep0失败修复、40中间SDKchecks/UIprobe等待与route清理历史在20261106T025841Z-sdk-existing-assets。
- 本轮是模型自主选择**已有**数据工件并合并，不是自动新数据多query/任意DAG/新预算协调；图表S4-A2单独green，S4-A新queryDAG与完整S4B门禁继续pending。parentM04未验收不发荧光。
- 下一步M04残余newquery多任务DAG：模型proposal只批准metric/time/依赖，server验证数量/预算/owner/currentsource/semantic与确认；新数据需原工具主干明确同意、执行确认/QA/receipt，不能以已有merge成功借权。真实modelWeb/current预算/defaultlatest/userdelivery仍须实际用户安全配置/许可，不自动重启/收费/读默认源或ledger。
- realClaude/defaultlatest/enterprisecalendarcutoffenum/非UTC执行/新modelcontext解引用/完整V2/生产MVP/验收仍not_run。未读保密原图PDF/公司信息/私有定位/defaultsource/ledger/hostKey，未安装/新增权限/费用/部署/Gitpush。每checkpoint生成双图，stepproof/hashsource一致才green，module需userauditdelivery才荧光。

---
以下历史不覆盖当前progress。

# 2026-11-06 S4已发布工件复用CHECK完成（revision235）

- 当前M04-C02-SDK DO/not_verified，仍未整体验收。D084继续到实际确认门禁不是新增费用/数据/安装/host工具/默认服务/部署/Git或userdelivery许可，D070/已验收模块与D053不reset保持。
- S4当前session成功SDK task→owner/conversation/current sem/model/source/schema/完整metricfilters/UTC period/原queryQApublication receipts→immutable artifact handles→serial≤4node TaskPlan→明确merge confirmation/live metadata→算术QA+新receipt/result hash→真实业务比较panel。只2–3已有taskIDs，无新SQL/model、无client自签assets/ACL；单位/覆盖/可加性/变化/取消/幂等门禁保持。
- 当前SDK/明确period/非空会话结果才显示“比较已有结果”，用户主动查同会话候选/选操作/顺序、核验后另勾确认，表/质量/中文限制/来源回执展示；不落rows进浏览器历史，原主题/聊天/真实pipeline不改。当前server机械创建input-contract→merge计划，SDK自主多查询/多工件工具桥尚未实现，不能虚称整体S4完成。
- 最终975后端（17新增merge服务+31原mergegold）/25前端/type/build/pip/source-stability passed，20261106T023151Z；6实际React/临时API/MCP UI checks+截图复核passed，非真实用户研究/默认运行/原业务45browser。self_review/失败修复与真实验收前置在20261106T021637Z-s4-session-merge。
- 首同源974pass/1旧上传preflightUPLOAD_FAILED，总失败历史有效保留；18上传专项及完整重跑均通过，根因未证实，无放宽安全断言/timeout或删除失败。图表需对应新proof/SHA/源码才恢复绿，不强制父M04验收荧光。
- M04不能当前关闭：sdk-real-gateway/最新版真实DeepSeekWeb/交互/defaultlatest required not_run，真实专用Key/现预算与来源权限须用户安全提供/确认；自主SDK多结果task/merge bridge、企业calendarcutoffenum管理/非UTC执行/完整V2仍未完成。不得拿人工复用局部验收替代这些任务，不改required=false绕门禁。
- 下一步继续可编码的SDK自主多工件任务桥，并按REAL_ACCEPTANCE_PREREQUISITES准备用户安全配置/有限实模型测试/明确验收scope。当前user“推进完”不是自动delivery，需实际audit/补验或explicit有限scope才能结案；不自动申请新账本额度/重启默认服务/引入新权限。
- 未读取保密原图PDF/公司信息/私有定位/默认数据ledger/hostKey，未真实费用/安装/扩权/默认服务/部署/commit/push；临时本机UI服务器自有且已停止。每checkpoint生成双图，step证据green与module已验收荧光分别定义。

---
以下仅历史，不覆盖当前progress。

# 2026-11-06 连续S3 SDK/Skill与S4合并金标准CHECK完成（revision230）

- D083用户明确允许已批准范围持续推进，不逐step等待继续；不包含新增费用/数据/依赖/host权限/默认重启/部署/Git或自动模块验收。M04DO/not_verified、D070与既有模块验收/D053不reset保持。
- S3-A/B已实现Web-only能力description/select、opaque current context token、批准Skill description→runtime固定hash正文；Skill1.0.8/toolserver1.0.3。新gate开始后危险计划/确认/execute/publish复核版本/route/body；parent核scope/manifest/Skill回执。既有legacy未进新目录的治理路径兼容，不冒称全任务强制迁移或企业授权。
- 实际SDK CLI+fake Messages+真实合成MCP L1/L2/拒绝新链通过，未实现L4不假RAG/不执行；固定32KiB正文无任意path，generation/clarification/Skill变更旧token失效。预算包含正文工具，handler扣当前工具后不重复收费；元数据/SQL/QA/receipt原gate不撤销。
- 已继续S4-B1后台合并离线金标准：可信caller-verified 2–4资产ACL/source/semantic/unit/grain/key/time/receipts/fingerprint及精度限制；可加且连续无gap/overlapsum、等长比较、同期间ratio，零/负分母/QA WARN/空结果限制，不因果不发布。真实资产引用/scheduler/多结果SDKQA发布尚未实现。
- 最终958后端（18新增SDKgate/Skill+31mergegold）/23前端/types/build/pip/source-stability passed，20261106T014049Z。self_review/初换行断言修复/957源变化stale保留在20261106T013250Z-s3-sdk-and-s4-gold。18+31在完整中；不拿中间102或957作当前指纹。
- 下一步S4-A/B：当前session服务端授权工件从原MCP+QA有效记录注册引用→TaskPlan≤4无环/有界/逐步owner版本预算→明确merge formula/粒度单位metric时间兼容→新质量回执发布。新数据任务回原取数主干明确同意/确认，不自发SQL/JOIN/多Agent/Python/费用；M05生产持久/保留与新权限需独立决策。
- 真实Claude/defaultlatest/企业日历截止枚举管理/非UTC执行/新modelcontext解引用/完整V2/S4真实任务/生产MVP/user验收仍not_run；未读保密图PDF/公司信息/私有定位/默认数据ledger/hostKey，未模型费用/安装/权限扩大/默认服务/部署/commit/push。
- 每checkpoint运行scripts/project_dashboard.py更新双图；step检查与源码一致才绿，父M04用户delivery/audit才荧光。已批准连续推进也不等于接受模块交付。

---
以下为历史，不覆盖当前progress。

# 2026-11-06 S3-A1能力与失败合同CHECK完成（revision226）

- M04-C02-SDK仍DO/not_verified，未用户整体验收；D070/已验收模块/D053不reset保持。
- S3-A1严格CapabilityManifest/RouteContext/适用性原因/opaque backend route token/失败矩阵已实现；owner/task/request/binding/authorization/Skill/budget/manifest变化失效，最多8能力/60回执。L1/L2优先、不支持或未审核L4不执行、L3仅旧受限canonicalSQL/实际工具范围。模块不执行查询或主动重试。
- SDK_safe新增机器recovery：permission stop/request access，UNKNOWN只查已有receipt、QA保留证据，缺确证的异常不retry；不生成成功/费用/新权限。read一次重试仅合同建议且须当前read-only/确证未提交/授权/预算，不自动发起。
- 55专项passed；完整909后端/23前端/types/build/pip/source-stability passed，20261106T011031Z。self_review/专项manifest/docs在20261106T011110Z-s3-applicability。非法bool model_copy探针的serializer warning如实保留，严格拒绝。原SDK CLI/假网关/合成MCP回归保持。
- 局部边界：尚未从真实服务绑定构建S3运行context，也无新SDK capability selection/执行route gate与Skill description→正文目录。图表S3-A拆A1合同与A实际SDK，不能把合同pass当整个S3完成。M04仍无模块验收荧光。
- 下一步S3-A SDK实际集成：固定能力description/selection工具与server-derived scope，危险工具和执行入口复核route token/manifest/Skill/当前上下文，不以模型自签授权；随后S3-B批准正文目录，实验候选不执行。继续真实SDK/假网关/合成MCP确认QA发布与拒绝金标准，不新向量库/训练/模型/依赖/hosttools。
- 真实Claude/provider/defaultlatest/new projection实际解引用/企业日历截止枚举/非UTC执行/production/MVP仍not_run；未读默认数据/账本/hostKey或保密原图PDF/公司信息/私有定位，未安装/费用/扩权/默认服务/部署/commit/push。
- 每checkpoint运行scripts/project_dashboard.py更新双图，step源/证据一致才绿，module需用户delivery/audit才荧光。图表是工程状态非业务界面/用户研究。

---
以下是历史，不覆盖当前progress。

# 2026-11-05 S2-C SDK槽位桥CHECK完成（revision223）

- M04-C02-SDK仍DO/not_verified，未用户整体验收；D070/既有模块验收与D053不reset保持。
- Web-only propose_structured_query固定治理工具/workspace_slots_v1已连接parent S1/current目录时间authority；包16KiB/task≤20请求，Skill1.0.7与fixed MCP1.0.2，fixture/realexperiment禁曝光。无宿主工具扩权/新真实模型调用。
- 已跑真实SDK/CLI+fake gateway+actual synthetic MCP：缺metric同任务wait→用户同意回答→re-propose→用户另确认→全输入执行/自动QA/PASS→receipt发布；UTC时间范围/等待取消也通过。无calendar的额外实际CLI检查1passed，已知指标只问缺时间，不生成authority/执行或增加预算。
- 完整854后端/23前端/types/build/pip/source-stability passed，20261105T094430Z；自审/初始nested schema defs失败修复、68pass旧Skill版本断言修复、额外证据在20261105T094143Z-sdk-slot-bridge。13新bridge测试在854内；额外1不在其中。模块audit/user delivery仍not_run。
- 新CLI工具模型只提结构slots，parent不信模型自签reference/timezone/calendar/cutoff/授权；旧计划/确认/回执失效、UNKNOWN不重提，结果行/历史不回模型。日历截止authoring/枚举实际审核源/非UTC执行适配仍待补，不把合成条件当生产已验证。
- 下一步S3：版本化能力manifest/Skill目录、适用性L1-L4路由理由和失败分型。模型动态选择，Harness只守权限/合同/预算/确认/QA/receipt，不改为固定全推理审批图，不安装新索引/模型/向量服务或新收费/权限。
- 真实Claude/provider模型、defaultlatest加载/new projection实际解引用、企业production/MVP/user体验not_run。当前sandbox权限变化，原生临时/预算句柄拒绝后仅经工具审批跑本机合成回归；未绕批准/放宽gate。未读保密原图PDF/公司信息/私有定位/默认来源或ledger/hostKey，未新增依赖/数据权限/默认重启/部署/commit/push。
- 每checkpoint运行scripts/project_dashboard.py更新双图；step检查证据/源码一致才绿，module用户验收audit才荧光。一键view-project-progress.cmd不操作业务API。

---
以下仅历史，不覆盖当前progress。

# 2026-11-05 S2-C1任务绑定协调器CHECK完成（revision219）

- M04-C02-SDK仍DO/not_verified，未整体验收；D070/已验收模块/D053不reset保持。
- 当前任务/S1 grant下的批准metric+grain目录、可信TemporalAuthority/timeMeaning/reference/calendar/cutoff/schema/owner绑定、结构解析回执；原Web确认/发布前检查metric完整定义/table/schema/grain/dimension/time一致。缺条件回执/越权/非UTC执行不兼容停止，不造结果。
- 27新实际服务合成+35离线共62专项passed；全841后端/23前端/types/build/pip/source-stability passed，20261105T074528Z。新测试runner禁用，实际MCP describe/原确认file/显式合成时间聚合与QA，不能当新SDK tool chain；自审/初始22fixture冲突失败修复在20261105T074527Z-s2-coordinator。
- S2-C拆C1“任务绑定解析与确认门禁”与C“SDK槽位工具桥与可恢复澄清”：本轮仅C1检查完成，C桥仍待做，整个S2-C/V2未完成。旧任务未进入新协调器时行为不改，不新注册HTTP/MCP工具/模型prompt。新authority仅可信内部session对象，真实生产管理/枚举审核源/非UTC执行适配未实现。
- 同提案解析幂等、不增加预算；条件/证据/澄清变化使旧receipt/plan/confirmation失效；UNKNOWN/已提交不重新解析/执行。图表依证据/源码同步，不自动验收父模块。
- 下一步S2-C：固定server-governed slots工具协议→受信时间目录/实际runner澄清等待回答→重解析/计划确认→MCP执行/QA/receipt；先SDK假网关+真实合成MCP实际闭环，不自动模型费用/结果行外发/新权限。缺日历/截止不能猜默认值；S3/S4/M03-B/M05顺序保持。
- 本轮未读保密原图PDF/公司资料/私有定位或默认数据/账本/宿主认证，未安装/模型调用/收费/扩权/默认服务重启/部署/commit/push。真实Claude/defaultlatest/新projection消费/生产/MVP仍not_run。
- 每checkpoint后运行scripts/project_dashboard.py更新双图；一键view-project-progress.cmd只看本机脱敏工程状态。复现pytest test_sdk_s2_coordinator.py test_semantic_resolution.py；完整scripts/check.py --module M04。

---
以下为历史，不覆盖当前progress。

# 2026-11-05 S2-A/B与工程双图CHECK完成（revision216）

- M04-C02-SDK仍DO/not_verified，未整体验收；D070主线、已验收模块与D053不reset。
- S2-A/B已有离线时间/批准目录确定性合同：aware reference_now、显式时区/批准日历/截止上限，自然日/明示半开日期、DST/歧义/溢出；目录scope/version/evidence/enum parent。35合成测试通过，不声称自然语言理解/完整S2或真实来源日历已绑定。
- D082工程双图在project-control/dashboard/index.html；view-project-progress.cmd一键打开127.0.0.1:8765实时页，每3秒取脱敏状态，有变化保存快照。每checkpoint后运行scripts/project_dashboard.py，规则记入AGENTS。step须done+passed+证据SHA+对应源码匹配才绿，module须closed+delivery/audit才荧光；M04未变荧光，原pending/生产门禁不被改绿。
- 最终814后端/23前端/types/build/pip/source-stability passed，20261105T065546Z；7图表合同+7浏览器场景+5实际live页检查通过，35 S2检查含在完整结果。自审/来源清单/失败修复在20261105T065542Z-s2-and-diagrams。4本机已验收模块荧光/4检查步骤绿；图表截图非业务45browser或真实用户研究。
- 下一步S2-C：从可信已批准的TimeMeaning/calendar/cutoff与目录证据组装真实S1授权绑定，接原SDK/Harness澄清/确认/QA/receipt；缺截止/日历不能猜默认值。再S3/S4→原M03-B/M05。不自动扩大模型输入/权限/费用/存储。
- 默认latest/业务浏览器本轮/真实Claude/生产/MVP仍not_run；图表临时预览已关闭，未操作8000/5173；未读默认数据/ledger/宿主Key或保密原图PDF/公司资料/私有定位，未安装/模型调用/收费/扩权/部署/commit/push。
- 快照更新：services/api/.venv/Scripts/python.exe scripts/project_dashboard.py；查看：view-project-progress.cmd。复现S2/图表：pytest test_semantic_resolution.py test_project_dashboard.py；完整scripts/check.py --module M04。

---
以下为历史，不覆盖当前progress。

# 2026-11-05 S1服务端集成CHECK完成（revision214）

- M04-C02-SDK仍DO/not_verified，未整体验收；D070主线、已验收模块与D053账本保持。
- 已将独立S1合同接入SDK当前服务记录：可信grant/绑定、预预算/配置/confirm/clarify重核；原metadata只一次describe。字段/语义/澄清为opaque引用，实际消费单源范围不因多选扩大。
- 澄清刷新request/consent/bundle、旧plan/confirmation tombstone；复核期间撤权不写回答，旧回执不可重新发布。失败先于预算/worker，重复回答不增加任务/预算。新projection/grant仅后台验证，不发模型或新增工具/API；空conversation仅task隔离，非生产认证/持久记忆。
- 最终772后端（含19服务专项+84合同）/23前端/types/build/pip/source-stability passed，证据20261105T061409Z；self_review/失败与102中间检查在20261105T060846Z-s1-service-integration。首770/source-change回归stale保留。PRD13/65、进度26/PRD5、Skill副本通过，原SDK CRLF保留，空格/tab独立及CRLF-aware diff检查通过。
- 下一步直接S2：显式reference_now/timezone/批准calendar_version/data_cutoff的确定性时间与目录槽位，歧义澄清；行业无关合成金标准→受控集成。之后S3/S4→原M03-B/M05，不提前选向量库/新模型/口径/权限。
- 默认latest/浏览器本轮/真实Claude/生产/MVP仍not_run；未读默认数据/账本/宿主Key、原图/PDF/公司保密信息/私有定位；未安装/真实调用/收费/扩权/部署/重启默认服务/commit/push。D053不reset，历史余额不作实时核验。
- 复现：services/api/.venv/Scripts/python.exe -m pytest services/api/tests/test_sdk_s1_context.py services/api/tests/test_agent_v2_contracts.py -q；完整services/api/.venv/Scripts/python.exe scripts/check.py --module M04。

---
以下为历史，不覆盖当前progress。

# 2026-11-05 M04-S1离线合同CHECK完成（revision211）

- 从revision208恢复，不重建；M04-C02-SDK仍DO/not_verified、未整体验收。D070主线、M01/M02/M04-A/M03验收及D053账本不变。
- 已实现独立RequestIntent/ContextEnvelope/TaskPlan m04-s1.1、旧AgentRequest无正文桥：owner/会话/task/generation、模型/语义/source/schema/auth版本，request/intent/context hash，明确同意/用途/字段/候选/引用、预算及无环输入输出。仅serial/execution_enabled=false，无行/全历史/Key/SQL/路径投影。
- 84合成专项+12额外边界probe通过；完整753后端/23前端/types/build/pip/source-stability passed，证据20261105T055123Z，self_review与Schemas/probes/失败修复在20261105T055215Z-m04-s1-contracts。26进度测试/5PRD测试、13模块65需求及Skill副本审计通过；Skill未改。
- 未注册新API/MCP工具，未修改默认SDK/Web执行路径；当前只离线合同，不能把S1测试当完整V2/真实源/模型理解/时间枚举/复杂合并成功。当前753不取代旧669/23/45历史：browser本轮not_run。默认latest加载、V2受控SDK集成、真实Claude、生产/MVP及用户验收仍not_run。
- 只读脱敏通用项目文件；没有读保密原图/PDF/私有定位或默认ledger/宿主Key。未安装/真实调用/收费/新增数据或宿主权限/部署/默认服务重启/commit/push；无D053 reset，历史余额不当当前实时核验。
- 下一步完成S1受控合成集成：从既有服务端任务记录组装可信grant/绑定，离线检查撤权、澄清版本/旧确认失效与投影；禁止客户端自签授权。再按S2时间槽位→S3路由目录→S4合并→M03-B授权RAG→M05后续，真实测试继续按原许可。
- 复现：services/api/.venv/Scripts/python.exe -m pytest services/api/tests/test_agent_v2_contracts.py -q；services/api/.venv/Scripts/python.exe scripts/check.py --module M04。

---
以下为历史，不覆盖当前progress。

> D081同步结果：通用架构提交ae86167已推main且远端SHA核一致；本收尾进度另提交，最新SHA以Gitrefs为准。保密源未上传公共项目。

# 通用架构已获限定GitHub同步授权，切换新窗口（2026-11-05，revision208）

## 当前状态
M04-C02-SDK DO / active / not_verified，未用户整体验收。D070主线是Claude Agent SDK+产品Skills+治理Harness，既有M01/M02/M04-A/M03有限本机验收不重置；原LangGraph比较分支保留。D080是通用架构规划调整，D081仅批准本次脱敏通用架构/PRD/规划Skill/交接进度同步既有GitHub；不含保密原件、内部业务信息或私有定位。

## 完成与证据
ARCHITECTURE_V2/R-U32/M04-B-AC06明确结构化请求、确定性时间/目录槽位落地、适用性L1-L4与失败分型、有界子任务、上下文/偏好/知识/资产分离及Skill审核/多轴质量证据；3相关project-pdca文件与对应安装副本同步。PRD13模块65需求、26进度tests、5PRDtests、Skillvalidator与diffcheck已检查，最终推送结果见本轮push-receipt和实际Gitrefs。

原运行代码本轮未变，最后669后端/23前端/45browser/types/build/pip证据20261105T024331Z；不能拿旧证据证明V2新合同。新RequestIntent/TemporalResolver/ContextEnvelope/TaskPlan/完整L2/L3/RAG未实现或未集成。默认运行版本/Key/端口重新核查，真实Claude/生产/整体MVP仍not_run；账本此前49/60估算2.75USD，当前使用前再核、不reset。

## 下一步：M04-S1
在现有API兼容下实现RequestIntent、ContextEnvelope、TaskPlan的有界合同及合成金标准：owner/conversation/task、模型/来源/语义/Schema版本、purpose/明确同意、允许字段、token/任务数量预算；排除完整历史/结果行/Key，版本变更与撤权失效；子任务无环、输入输出/粒度/单位/覆盖明确。先合成隔离测试，再受控集成，不自动收费或扩大数据授权。后继S2时间/目录槽位→S3能力适用性/Skill检索→S4复杂合并→M03-B授权RAG→M05资产/记忆/正式任务→M06/M07/M08。真实验收按原门禁。

## 保密与操作边界
仅读本项目脱敏通用文件，禁止保密源资料/PDF/逐页摘要/内部系统指标字段案例/水印或私有仓库定位进入公共项目、规划Skill、fixture/RAG/模型调用。D081是限定发布许可，不是公开所有衍生材料的永久许可；不自动新增模型/费用/依赖/公司数据/宿主工具/生产部署或后续Git操作。不得继承助手凭证、读hostKey/settings/hooks，UNKNOWN执行不重提、不换key/引擎绕路。

新窗口第一句见NEW_WINDOW_PROMPT.md。本轮只写交接与限定同步，不提前实现V2或擅自关闭M04。

---
以下仅历史，不能覆盖最新progress。

# D080通用架构与规划Skill修订已检查（2026-11-05，revision206）

本轮按用户要求把受限源资料在本项目之外独立private归档，原图/PDF/私有资料定位与业务内容未写本项目。PDF24页/20原图按序保留水印，渲染/逐像素/远端private与文件/commit检查通过。细节只在私有归档，不由本公开handoff泄露。

本项目新增`project-control/ARCHITECTURE_V2.md`、R-U32/M04-B-AC06及`skills/project-pdca/references/governed-agent-design.md`：结构化意图/时间目录确定性落地、适用性L1-L4/失败分类、有界TaskPlan、ContextEnvelope/状态偏好知识资产分離、Skill版本审核/多轴来源质量证据。保持D070SDK/已验收模块/预算与真实门禁，不照搬具体业务/角色/系统/数字/技术栈。3相关project-pdca文件同步对应安装副本，仅本项目规则。

PRD13模块65需求/Progress26tests/PRD5tests/Skillvalidator/字节一致/diffcheck通过；产品源码仍对应669/23/45历史基线，V2仅规划，新RequestIntent/TemporalResolver/TaskPlan/ContextEnvelope实现/集成not_run。M04DO/not_verified。新衍生架构/Skill文件未commit/push公共仓库，staged为空；脱敏不等于IP公开许可，公开推送需另确认可公开范围。未模型调用/收费/生产/读取Key/数据查询/安装/宿主工具扩权。

下一步按ARCHITECTURE_V2做M04-S1最小兼容Schema与合成金标准，先守owner/版本/consent/不外发全历史结果行，再时间槽位/能力目录/复杂任务/授权RAG/原M05后续。新权限/数据/费用不从资料或“继续”推导。最新自审证据D080_CHECK_REPORT；不得读取受限源来写公开案例或训练fixture。

---
以下仅历史。

# GitHub同步完成（2026-11-05，revision204）
已按D079将此前基线702cabe和本轮当前A2.2源码/文档/独立合成证据推main712c415f6aa2675f8529769c3d85fcd78dee2703，远端SHA核一致；LangGraph比较分支92d0b03未变。669后端/23前端/45browser/types/build/pip/source-stability通过，最新证据20261105T024331Z。状态收尾另提交，最新Git SHA以refs为准。不等于部署或用户验收；runtime/Key/账本/上传/语义/临时draft未上传。

下一步最小会话context安全合同/合成评估；default最新运行/实模型需用户重载/Key/明确动作与有限预算，49/60/2.75USD不reset。M04DO/not_verified；完整L2/L3/RAG/C/Claude/生产/MVP后续，不能据PRD或Gitpush推导授权。

---
以下仅历史。

# GitHub已更新基线，继续A2.2公开模型意图本机CHECK完成（2026-11-05，revision203）

D079用户明确“最新推GitHub后继续”。此前642/23/45源码指纹核一致、规则扫描未见secret匹配、当前evidencehash核一致，源码/文档/独立合成证据已非forcepush main702cabe并lsremote核SHA；LangGraphbaseline92d0b03未变，未部署/真实费用/数据授权或模块验收。runtime/Key/上传/语义/账本/venv/tmp/draft忽略。

- 继续A2.2：模型工具间完整TextBlock公开未来意图，4条/500字符/16待处理ID，按锁定CLI同ID拆块组合，unsafe后块毒化整个消息、无原文失败diagnostic。ThinkingBlock/StreamEvent碎片不转发；runner/API双层拒绝数字/成功声明/Key/URL/path/SQL/code，来源标“模型公开意图，非执行回执”。提交/发布后不接收，不新增model请求/工具/费用，原授权/路由/确认/MCP/QA/usage/receipt不变。
- 最终669后端/23前端/45browser/types/build/pip/源稳定全部通过（024331Z results/A22_CHECK_REPORT）；第一次SDK拆块缺notes、旧diagnostic隐私断言与两次本机CLI等待超时失败保留，受影响复跑与最终全量通过，未放宽timeout或QA/SQL。间歇启动风险根因未独立证实。
- SDK假网关+真实合成MCP/CLI测试，UI-only快照非实模型/用户研究。模型notes不合门禁就省略，事实/结果仍可用；并非任意token流/思维链/全模型语义真值认证。
- 当前服务未重启；API200/modelunconfigured/0task，最新A3/A2.2加载与真实体验not_run。账本49/60/估算2.75USD不变，仅够模型重测0.25+SDK2USD一任务；更多需补授权、不reset。
- 下一步：推送此次完整通过增量并核真实SHA，之后最小会话上下文/完整业务L2/L3合同与合成评估按已批准路线继续。新业务口径/公司数据/结果历史外发/费用/host工具需新边界；B RAG/C多源导出/PythonQA/Claude/生产/MVP后续not_run。M04仍DO/not_verified，不自动验收。

---
以下仅历史。

# 下班后自主推进：A3-M1本机CHECK完成（2026-11-04，revision198）

用户报告已手动重启A2.1并明确要求继续无需人工的工作。本轮未重新初始化、未请求Key/真实调用、未commit/push。D070/071/072-D/075/076/077/078、已验收模块及真实门禁不变。

- A3-M1：只限当前绑定单来源单表，新增list_authorized_tables/search_authorized_fields与canonical已批准口径派生load_topic_sql_template/propose_topic_query。L1匹配不可改走L2；模板receipt绑route/Skill/source/task/schema/澄清；参数仍经原编译/AST/字段/grain/预算/显式确认/MCP/自动QA/receipt发布。没有开放自由SQL/未批准metric/新数据源/多表/host权限。
- 安全修复：原_set_plan只比metric ID，现完整定义比较，阻止同ID偷换字段/算子/单位；提交后禁改计划。query_path由实际计划+发布回执核验，正文明确L1/L2，标签不作质量认证；实际工具标签按真实L2提案显示。
- Skill1.0.6、工具1.0.1、模板1.0.0。L2只是已有批准指标派生单表模板基础，不是完整企业业务主题Skill。L3目前只有metadata发现，不是自由SQL/无语义/多表/分区；未知分区不猜。
- 最终642后端/23前端/45浏览器/types/build/pip/源稳定全通过，证据`project-control/modules/M04/evidence/20261104T101013Z/results.json`与`A3_M1_CHECK_REPORT.md`。SDK假网关+真实合成MCP9步/全输入150/51匹配/2组/总6375是独立合成金标准，非企业经营数；新UI快照独立标mock，非用户研究。PRD13模块/64需求、5 tests及progress26tests通过。
- 用户重启A2.1后监听PID8000=32324/Vite30252，18:01:32创建，200/模型unconfigured/0任务/原来源启用。A3源修改在其后，default A3 API未加载；本轮不打断用户服务或绕过前轮重启拒绝。不要求用户今晚操作。
- 只读账本49/60/估算余额2.75USD不变，不reset；重测0.25+一个SDK任务2USD只够一次真实复测，更多需补授权。Key/收费/公司数据/截图SQL/host工具/安装/委派均未使用。
- 下一轮可无需真实Key做完整L2/L3合成合同/评估及公开模型消息脱敏流/最小会话上下文设计调查；不能把新业务口径/公司表授权/外发/费用通过“继续”推导。B M03授权/合成文档RAG及C公司多源/导出/QA按原顺序。真实A3/Claude/生产/MVP仍not_run，M04DO/not_verified未验收。

---
以下仅历史。

# A2.1 常规Agent式对话本机CHECK完成，默认API待手动加载（2026-11-04，revision195）

用户再次指出“纯卡片，不像常规Agent”；原PRD连续对话描述过于笼统，已登记D078，新增R-U31/M04-B-AC05并同步PRD/原话/索引/需求/specs/plan/UX/ROADMAP。不是用户验收A2。截图仅参考，未复制公司数据/SQL/图片或开放其宿主工具。

- 已实现：顺序化公开治理说明/真实工具标签/穿插同任务澄清回答；模型最终正文安全标题/列表/强调、后端权威数字与内嵌表格；SDK没有大型result-card壳、技术回执折叠。Skill1.0.5/prompt要求正文报告，多TextBlock最终正文保留；原预算/确认/幂等/版本/QA门禁不变。
- 最终完整631后端/23前端/45浏览器/types/build/pip/源稳定全通过：`project-control/modules/M04/evidence/20261104T092140Z/results.json`/`A21_CHECK_REPORT.md`。首次091236Z源变化检查stale保留；不能拿旧清单作当前证据。SDK测试假网关+真实合成MCP，UI-only场景非实模型/用户研究；PRD13模块/64需求、5测试与progress26测试通过。
- 本轮重启命令被执行环境拦截，未停止/重启或绕过；旧launcher20164/8000与5173仍200，模型未配置、0任务，默认API尚未加载新增dialogue字段。Vite可能热载UI，不表示API生效。需要用户手动关闭本项目原开发服务后启动start-workspace.cmd，再网页重输专用Key并显式选择复测。
- 原来源启用、D053账本49/60/估算余额2.75USD不变；只够0.25连接重测+一个2USD SDK复测。三项需新补预算授权及实现，不reset；未自动调用模型/增加收费/commit/push。
- 过程消息当前来自治理事实，明确标注，不冒充模型thinking；逐条模型中间公开消息安全流式、跨独立任务语义继承仍未实现。真实A2.1体验/Claude/生产/MVP not_run。A3 L2/L3→B M03 RAG→C公司多源/下载/PythonQA按原顺序后续，需相应数据授权；M04仍DO/not_verified，未关闭。

---
以下仅历史。

# A2 本机检查完成，等待用户真实复测（2026-11-04，revision191）

- 最终627后端/20前端/45浏览器/types/build/pip/源稳定检查通过，证据 `project-control/modules/M04/evidence/20261104T082927Z/results.json` 和 `A2_CHECK_REPORT.md`。失败/修复历史保留，self_review非独立审计或用户研究。
- 连续消息/工具进度/报告、同任务澄清API、幂等/owner/generation/模型/语义/来源/Schema/取消重核、旧确认失效、自动QA发布及严格有效usage门禁均已实现。两轮/1600字符/共享16步20工具6元数据200K/600秒；不开放宿主Bash/Read/Write/Key。
- 最终检查后安全停止仅本项目进程树并隐藏启动，launcher20164，8000/5173 loopback200；Key未配置须用户重输。原授权来源启用、语义1与账本49/60保留，旧内存任务不跨后端重启。
- D053估算余额2.75USD，连接重测0.25+一个SDK任务2USD后约余0.50；只能先做一个真实场景，三项需补充预算授权/实施，不允许reset账本。真实费率/账单未知。
- 下一步：设置→重输专用Key→测试/启用deepseek-v4.1-flash→选择已授权来源/语义→显式选择一个复测（建议同任务澄清主路径，但未登记为用户选择）→另确认执行→反馈非秘密任务ID/阶段/QA。不要回传结果行/业务聚合值/SQL/Key；旧UNKNOWN不自动重提。见最新REAL_RETEST_RUNBOOK.md。
- M04仍DO/in_progress/not_verified，未验收。A3 L2/L3、B M03 RAG、C公司多源/导出/Python QA后续；新公司数据需新授权。真实DeepSeek本轮三项、Claude、生产/MVP均not_run。无新安装/真实调用/commit/push；D070/071/072-D/075/076/077及已验收模块不变。

---
以下仅历史。

# A1 真实使用失败，可靠性修复与新方向规划完成，待新窗口（2026-11-04，revision186）

用户真实 A1 使用否定了卡片式/终止式交互：两个筛选/分组任务因“发布后撞 8 步 max_turns”被误判为 `AGENT_RESULT_UNKNOWN` 并丢弃已发布结果；一个含糊问题进入终止式 `NEEDS_CLARIFICATION`。工作树已有可靠性修复（publication 存在时成功、后端自动发布、Web 16 步/20 工具/600 秒、max_turns 回归测试），**专项 23 passed，完整回归/浏览器/types/build/真实复测未跑**，证据 `project-control/modules/M04/evidence/20261104T075000Z-reliability-fix/`，fingerprint `64c7ed98d618ac6c9d8b3a6467674fa693c646685c98e851c9534203ef73f0b5`。

用户明确新方向 D-M04B-AGENT-EXPERIENCE-077：连续对话 Agent + L1 指标引擎→L2 主题 SQL Skill→L3 元数据/受控 SQL→L4 知识/RAG，SQL 前口径/表/字段/分区/权限确认，可恢复澄清，QA/来源可信度/报告；参考截图仅交互参考，公司数据/SQL 未复制。规划见 `project-control/modules/M04/AGENTIC_CONVERSATION_L1L4_PLAN.md`；新窗口先跑完整回归，再做 A2 连续对话/可恢复澄清/报告，之后 A3、B RAG。只使用治理工具，不开放宿主 Bash/Read/Write/Key；真实 Claude、生产、M05–M08 与整体 MVP 仍 `not_run`。

本机 8000/5173 仍在运行，但加载的是可靠性修复前的 A1 代码；新窗口核对归属后，在完整回归后重启，模型 Key 需重输。未 commit/push。

---
以下仅历史。

# Agentic 单源 SQL A1 完成，等待用户验证（2026-11-04，revision185）

D-M04B-AGENT-EXPERIENCE-076 A / A1 已实现并通过本机全回归：单源单表已发布指标增加受控筛选 `eq/in/gte/lt`（最多 5 组、`in` 最多 200 值、按真实字段类型参数化、AST 白名单）、SDK 工具可选 `filters/time_range`、Skill 1.0.3、`AgentTask.answer` 自然语言回答、实际表/指标/Agent 事件右侧摘要、终止式 `request_clarification`。最终 **617 后端/20 前端/44 浏览器/types/build/pip** 通过，证据 `project-control/modules/M04/evidence/20261104T062640Z/results.json` 与 `AGENTIC_SQL_A1_IMPLEMENTATION.md`，fingerprint `1850298d4ecc5fcb66ebb031d0ae03022bbaff32bdbc45de4a4dcd83d375e144`。

本机服务已重启加载 A1（8000/5173 loopback 200）；已发布语义、来源和估算账本保留，**模型 Key 在旧进程内存中，重启后已丢失，需要用户重新输入并测试/启用**。真实 A1 Web 测试待用户显式执行；RAG 业务知识文档、多表 JOIN、企业 Hive、导出/QA 报告未实现；参考截图仅交互参考，公司数据/SQL 未复制。真实 Claude `sdk-real-gateway`、个人 API 的 SDK 绑定、生产与整体 MVP 仍 `not_run`。

---
以下仅历史。

# 真实测试准备完成，等待用户操作（2026-11-04，revision182）

本机服务已由当前窗口启动并保持运行：网页 `http://127.0.0.1:5173`、API `http://127.0.0.1:8000`（loopback 200）。默认库有 1 个启用来源（Excel 订单表，`c0ea94d5-d9e0-406d-8037-6b018f7ff871`，表 `t0`），**0 个已发布语义**。已准备 `DEMO_SEMANTIC_DRAFT.json`，并通过实际来源校验：`valid:true`、无 issue、`rows_read:false`，但**未发布**，仍需用户人工批准。估算账本已用 15/60 单元，足够本次模型测试（1 单元）与 SDK 任务预留（8 单元）。

需要用户手动完成：① 网页输入专用 Key → 模型测试 → 启用 AI Plan `deepseek-v4.1-flash`；② 知识库上传/校验/批准发布演示口径；③ 工作台发送问题并确认执行。详见 `project-control/modules/M04/evidence/20261104T032252Z/REAL_WEB_TEST_RUNBOOK.md`。真实 DeepSeek Web、Claude 官方支持、个人 API 的 SDK 绑定、生产与整体 MVP 仍 `not_run`；不自动调用/收费/换模型/新增端点/读取宿主 Key。

---
以下仅历史。

# SDK/Web 模型绑定切片完成，等待真实 DeepSeek Web 用户测试（2026-11-04，revision181）

本轮完成 next_action：选中的 AI Plan catalog 模型已绑定到 SDK runner / 默认 Web 问数路径。服务端 catalog 引用解析、真实用户确认桥、2 USD 任务估算预留（8×0.25，D053 不 reset）、模型/语义/来源/Schema 失效、执行/质量回执二次核验与 engine 标识均已实现。个人 API / 非 AI Plan 模型保留既有 LangGraph 路径。最终 613 后端/20 前端/44 浏览器/types/build/pip 通过，证据 `project-control/modules/M04/evidence/20261104T032252Z/results.json` 与 `SDK_WEB_BINDING_IMPLEMENTATION.md`，fingerprint `1fd8ffff644261a56caf5c6abcfa1b55895a9fa6d3b4c29a5a6952a282fcc628`。

真实 DeepSeek Web 调用、Claude 官方支持（`sdk-real-gateway`）、个人 API 的 SDK 绑定、网关自动发现、价格/上下文元数据、生产与整体 MVP 仍 `not_run`。下一步由用户在本机 Web 显式选择已测试/启用的 AI Plan `deepseek-v4.1-flash`、输入专用 Key、发送问题并确认，触发真实 DeepSeek Web 测试；不自动调用/收费/换模型/新增端点/供应商。`deepseek-v4-1-flash-261017` 仍是网关返回版本别名，不能作为请求 ID。

M01/M02/M04-A/M03 验收、D053 预算及 PG/生产后补不变；M04 仍 DO / in_progress / not_verified，未整体验收。服务已停止，5173/8000 无监听；未 commit/push；MVP 未完成。

---
以下仅历史。

# 多模型目录/选择器首切片完成，下一步 SDK/Web 绑定（2026-11-04，revision180）

用户要求开新窗口推进下一步。本轮只更新交接/进度/session，不重跑测试。当前 M04-C02-SDK 仍 DO/in_progress、not_verified；模型选择器首切片已实现并通过 606 后端/19 前端/44 浏览器/types/build/pip，证据 `project-control/modules/M04/evidence/20261103T101648Z/results.json` 与 `MODEL_PICKER_IMPLEMENTATION.md`。

已实现：同一连接下多模型注册/移除、每模型独立测试/启用、服务端 catalog、Agent 按 catalog 引用解析 provider、工作台可搜索/分组选择器、设置页模型目录管理；MVP 默认 AI Plan 预填 `deepseek-v4.1-flash`。catalog 不自动枚举网关模型，价格/上下文未知不伪造；未复制截图第三方模型/价格/Effort/Ultracode；未接入 SDK runner/默认 Web 业务。

D072-D 证据保留：`deepseek-v4.1-flash` 在干净合成 fixture 成功（8步/7工具/23080 tokens，发布11325 PASS，Job峰值8≤10，Skill1.0.1）；`deepseek-v4-1-flash-261017` 被网关400拒绝，不能作为请求名；第一次污染运行和 clean max-turns 运行保留为失败历史。DeepSeek 成功是非 Claude/unsupported 实验，不关闭 `sdk-real-gateway`（Claude）门禁，不自动回退 LangGraph。

下一步按 progress.next_action：把选中的 catalog 模型绑定到 SDK runner/默认 Web 问数路径；保持服务端 resolve、模型变更使旧计划/确认/回执失效、预算/确认/幂等/自动 QA/回执门禁。完成后由用户显式触发真实 DeepSeek Web 测试；不自动发现网关模型、不新增端点/供应商、不读宿主 Key/settings/hooks、不自动收费/扩大外发/commit/push。

本轮未 commit/push；开发服务已停止，5173/8000 无监听；M01/M02/M04-A/M03 验收、D053 预算及 PG/生产后补不变；MVP 未完成。

---

以下仅历史。

# M04-C02-SDK S02离线实现与全回归完成（2026-11-03）

D071固定wheel项目venv离线安装完成：SDK 0.2.177＋CLI 2.1.317，无旧包替换。S02实现受控`governed:data-query` plugin、最小环境/专属Windows Job runner、指标优先/结构化受控SQL、明确确认、真实MCP、自动QA与回执发布。9项SDK专项通过，8模型步/7工具，合成150行聚合11325且结果行不回传模型；宿主全局CLAUDE.md已隔离。最终602后端/17前端/44浏览器/types/build/pip全部通过，证据`project-control/modules/M04/evidence/20261103T074400Z/results.json`与`20261103T071717Z-sdk-s02/results.json`。

真实AIPlan/Claude模型、真实收费、默认Web迁移、生产与MVP仍not_run；当前DeepSeek不属于官方支持的Claude Code网关模型路径，不自动换模型/端点/供应商或回退LangGraph。M04仍DO/not_verified，未整体验收；M01/M02/M04-A/M03验收、D053预算及PG/生产后补不变。本轮未commit/push，服务已停止且5173/8000无监听。

下一步只读确认AIPlan是否存在账号授权Claude模型及base URL/auth和完整协议，再另列用户显式真实SDK最小测试许可。用户已要求切换新窗口，首句续接prompt已整理到`project-control/NEW_WINDOW_PROMPT.md`；revision172仅更新交接与session状态，未重跑测试。

---
以下仅历史。

# SDK主线交接已推送（2026-11-03，revision164）

D070：当前主线Claude Agent SDK＋产品Skills＋治理Harness，M04-C02-SDK PLAN。方案/PRD/需求/项目Skill及其安装副本/CHANGELOG已更新。GitHub main的方案提交ce14cd4、LangGraph保留分支codex/langgraph-baseline-20261103=92d0b03已atomicpush并ls-remote核一致；本收尾记录另commit/push，最新提交以Git refs为准。

SDK尚未安装/实现或实网关验证，运行代码仍旧C01迁移基线。文档审计13模块/60需求、31tests+9subtests及Skill同步通过；旧593backend/17frontend/44browser未重跑、不当SDK证据。原LangGraph计划/PRD归档，旧成果不删，比较效果not_run。

先Skill路由/探索澄清→指标优先或受控SQL→治理执行→自动QA→质量回执核验发布。安全不靠Prompt/Skills/hooks，默认不开放Bash/Write/任意Read/宿主认证或settings；先核版本/内置CLI/许可/Windows/网关/多轮预算，再明确安装许可。无需再次选择SDK、提供聊天Key或重问预算/PG生产后补；旧“保留LangGraph主线”已被D070替代。未重启/收费/生产查询，M01/M02/M04-A/M03验收不变，MVP未完成。

---
以下仅历史。

# 2026-11-03 当前主线改为 Claude Agent SDK（revision162）

D070是用户明确的新方向：SDK＋产品Skills＋治理Harness，覆盖旧“坚持LangGraph/禁止SDK”主线选择。M04原ID保留，M04-C02-SDK回到PLAN，SDK运行not_run。先Skill路由/加载、动态探索澄清，指标优先或受控SQL；取数内部必QA，发布核回执，Prompt/Skills不替代安全。

已将完整LangGraph C01及未push成果保存为codex/langgraph-baseline-20261103 @92d0b03，供未来同任务/工具/数据/预算对比。main暂继承旧源码用于迁移，尚未实现SDK，不声称引擎已切换。旧593backend/17frontend/44browser仅历史基线，未重跑SDK；M01/M02/M04-A/M03有限本机验收、PG/生产/预算门禁保持。

本轮更新方案/PRD/需求/项目Skill及其安装副本/更新日志，不安装SDK/CLI、不重启/读Key/收费/执行生产SQL。下一步先核确切SDK/内置CLI版本/许可CommercialTerms/Windows隔离、工具权限和现AIPlan网关兼容、有限多轮预算/最小外发，再列明确安装批准点；不重问SDK方向。官方文档站403，officialPythonREADME/types调研成功，main源码不当锁版。GitHub推送状态以后续同步证据为准。

---
以下历史状态不能覆盖当前D070。

# 2026-11-03 新窗口交接（revision161）

本次只保存交接、校验进度并复核源码指纹；未重跑测试、重新检查实时服务、停止/启动进程、读取Key或调用真实模型。最近实际测试仍为11月2日094834Z：593后端/17前端/44浏览器及types/build/pip通过，当前源码指纹一致。M04-B/M04-C01仍DO，未整体验收。

现在无需用户提供Key或再次批准方案。下一步先由新窗口只读核当前API/启动器归属与Agent能力；11月2日API404及所有PID仅历史，不推断当前状态，不继承exec、不盲杀、不另开重复启动器。若需要停止/重启，遵循授权边界。真实网关闭环需要用户在网页安全配置/测试/启用模型，选择已发布启用口径与来源，明确发送问题并人工确认查询；可在新版服务就绪后进行，不聊天给Key、不搬宿主令牌、不自动付费。

LangGraph及26个hashlocked新增依赖已安装，不重复安装。M01/M02/M04-A/M03有限本机验收不变；真实网关JSON问数required/not_run、L2/L3/L4/JOIN及M05–M08未完，保留全部发布门禁，预算/PG后补不重问。源码/交接未commit/push。以progress.json和自动HANDOFF为真源。

---
以下是历史状态。

# 最新状态：M04-B C01 回归通过，仍 DO（2026-11-02，revision 160）

D-M04B-PLAN-INSTALL-069 已获用户“允许该方案”批准并实施。LangGraph 1.2.19 / 26 个新增哈希锁包已安装，无现有包替换。单表 count/sum/ratio、维度/明确时间、受限模型 JSON、服务端 AST/权限/版本、人工确认、独立受治理 MCP 全输入聚合、QA/结果卡已接入工作台。

最终 `project-control/modules/M04/evidence/20261102T094834Z/results.json`：593 后端、17 前端、44 浏览器通过，types/build/pip 退出0；源指纹复核一致。33 Agent 专项包含在后端中。独立 fake-model + 真实本机 MCP 合成150行结果11325不代表真实网关/公司业务验证。前三次失败及修复原样保留，当前 self_review 只覆盖 C01，不是完整模块审计。

最新只读核：8000 的运行 API 仍 Agent capabilities404；5173 Vite 正常。需安全加载新版 API 后，用户网页配置/测试/启用模型、选择已发布启用口径并勾选来源、明确问题/必要字段外发，再确认查询。不要另开重复启动器；原启动器安全停止再运行 start-workspace.cmd。当前PID仅观察，后续操作先核归属；本轮没有停止/重启、读取Key或自动真实模型收费。Key只用户网页安全输入，不聊天提供或搬宿主令牌；预算和保存来源不重置。

M04 保持 DO，真实网关 JSON → 已批准语义 → 授权 MCP 结果仍 required/not_run；L2/L3/L4、JOIN 关系/粒度合同与 M05–M08 未完成，不能称整个 MVP 完成。M01/M02/M04-A/M03有限本机人工验收及原 PG/生产/公网/历史模型门禁不变；模型目录/复用Key仍待办。源码与此次交接未 commit/push。

下一步以 progress.json 的 next_action 为准。详细 evidence：`project-control/modules/M04/evidence/20261102T094834Z/checkpoint-review.json`。

---
以下仅为历史，不覆盖上述当前状态。

# 最新进度：M03已验收，M04-B进入PLAN（2026-11-02）

用户“我已验收，你继续推进M04b吧”明确D067。知识库新版GET200；页面旧backend提示修复后17frontend/42browser/types/build实际passed，560backend非frontendcodehash未变复用。M03本机单表producer closed/local_ready，其他未来语义/RAG/JOIN及实际Agent消费RGnotrun保留。

当前M04原ID=M04-B/M04-C01/PLAN。plan.md已规划LangGraph有限图：已批准语义→受限modelJSON计划→确定性SQLAST/权限/版本→人确认→新受治理local聚合MCP→全量结果QA/结构卡。现previewonlyAPI不能聚合，不以100行算总体，也不扩权旧6toolHTTP/PG。

LangGraph1.2.19（2026-10-30）MIT/Python>=3.10与WinCPython3.12.14wheelmetadata核；pipdryrun只26新增0替换，无实际安装。候选pins/hash/licenses明确，LangSmith/SDK传递包外部trace禁止、hostKeys/env不继承，nativecompat/graph/fullbaseline要安装后测。

待D069一次确认推荐PLAN及项目venv依赖安装、新local聚合contract/人工确认/QA。方向批准不是安装/真实调用/生产部署权限，确认前不实施Agent；既有预算/PG后补不重问。第一C01后继续C02C03/JOIN等完整模块范围，不能单表成功就说MVP完成。

原有限本机验收/requirednotrun/旧模型failed历史/生产riskgate保持。此次未收费/读Key/重启服务/安装/SQL/push；模型目录Keyreuse仍待办。
