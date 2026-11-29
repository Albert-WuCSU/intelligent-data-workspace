# S2-C SDK槽位桥 self_review（2026-11-05）

## 范围与接入
- 本切片为Web-only server-governed `propose_structured_query`，不是SDK宿主工具或任意SQL能力。工具需批准Skill/当前route，调用前后复用S1/current sem/source/model/consent，以及S2协调器的当前目录/时间证据、确认/发布gate。
- `workspace_slots_v1`固定消息合同：不接收路径/owner/权限/Key/数据行；候选IDs≤8、批准grain分组≤3，单包≤16KiB、任务≤20处理请求，最多等待原确认时限，仍共享16模型步/20tool/200K/600秒与D053任务预留。id/protocol/task binding严格校验，过期或跨任务响应拒绝，不静默重试。
- 固定runtime消息文件由服务端创建任务root决定，不从模型路径计算；父链link/junction检查，文件size/JSON/响应完备性验证，单飞后台处理。server的异常固定deny，不回显原始异常/默认业务数据/secret。超限/取消/UNKNOWN不会新建任务或换key执行。
- parent不信模型reference/timezone/calendar/cutoff/evidence；只从已批准当前TimeMeaning与显式trusted TemporalAuthority落地。无authority必须澄清而非用用户普通回答创建权限；模型回答带入当前task请求上下文重新解析，旧receipt/plan/confirmation失效。无字段名默认日历/主机时间/枚举推断。
- 新Skill1.0.7：指导结构意图、已知槽位不重复问、ANSWERED后同任务re-propose、另需执行确认、失败不legacy绕权。固定MCP server1.0.2仅bridge曝光时；fixture/real_gateway_experiment仍不启新工具且server1.0.1，模式flag严格布尔。本次只变本项目产品Skill，未改规划Skill/系统Skill/安装副本。
- resolved结果仅验证已请求ID/维度与UTC民用日期范围，用现compiler产生plan/SQL/hash；hash含S2解析receipt，旧无slot hash输入保持兼容。parent确认/发布比对当前S2回执，旧工具不能绕过missing/denied。非UTC解析不伪称执行支持，枚举/任意filters不新增权限。

## 产品路径与数据隔离
业务仍提问→必要澄清→回答→另确认执行→真实QA/receipt报告。没有新增技术表单，已有黑白主题/历史/实际pipeline/正文证据不撤回。新槽位消息不带完整历史、行/业务聚合数字或凭证；执行结果继续backend留存，model tool只拿执行/质量回执。缺日历且metric已明确只询问时间证据，不反复问指标；明确改为全量也必须用户回答/模型重提/另确认。

## 已跑检查与真实失败
- 真实SDK CLI + fake gateway + actual synthetic MCP，澄清等待/回答→re-propose→显式Web确认→完整合成聚合→自动QA/PASS→有效publication成功；另UTC timeRange闭环和等待取消。新测试不以手工聚合代替工具链。
- 初次实际time失败：工具schema $defs在slots内部，引用从root定位失败；修根级$defs，不放松字段/时间/断言。time筛选重跑4passed（含mode/timeout匹配项）。
- 较广SDK/Web回归68pass/1fail：旧fixture锁版本1.0.6而产品升级1.0.7，改精确新版本断言，所有isolation/MCP/QA/receipt/token/预算断言保留。全套源冻结回归在运行，以最终结果为准。
- pure响应完整/包limit/错task/mode3passed；额外证据脚本真实CLI“无批准日历”1passed：不生成authority/未执行/只问缺时间/可取消/预留还是8。
- 当前sandbox原生PinnedObject/pytest临时cleanup被拒；经工具批准仅在沙箱外执行合成回归，没有禁用OS/产品安全门禁、绕批准或安装依赖。PATH中python不可用改已存在项目venv，不触碰hostKey/config。

## 仍未验证
真实模型/Claude、默认latest服务加载、企业真实日历cutoff/enum审核管理提供者、非UTC执行适配、新上下文projection向模型实际解引用、完整S3/S4/RAG/生产/MVP、真实用户体验验收not_run。合成成功不是经营结论、用户研究或因果。保密原图PDF/公司资料/私有定位/默认来源/默认账本未读取或修改，无新增模型费用/权限/依赖/部署/默认重启/commit/push；D053不reset。

## 回滚与下一步
可撤固定bridge/helper及Web选配、Skill工具说明，恢复旧mode/tool曝光；不删原任务数据/预算/QA/失败证据或保留分支。本模块仍DO/not_verified，局部self_review不替代完整audit/user acceptance。若最终回归通过，则标S2-C有限本机链路检查通过并更新双图；后继S3能力适用性/route理由/失败矩阵与Skill目录，不默认安装新索引/模型或扩大工具。

## 最终CHECK结论
完整`services/api/.venv/Scripts/python.exe scripts/check.py --module M04`退出0：854backend（新13 slotbridge测试）/23frontend/types/build/pip/source-stability通过；后端542.39秒。fingerprint `0727407cdbd9f4a8c6c95f19ded11ee92f9fb598ba33fefb03a9c182697468e9`，证据`project-control/modules/M04/evidence/20261105T094430Z/results.json`。额外无批准日历实际CLI检查1passed，不在854中，脚本可复现。新槽位工具及Skill1.0.7有限本机链路self_review通过；整体模块M04未验收/audit not_run，真实provider/默认latest/生产/MVP依旧not_run。
