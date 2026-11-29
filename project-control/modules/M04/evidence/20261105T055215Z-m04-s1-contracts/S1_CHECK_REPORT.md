# M04-S1 CHECK / self_review（2026-11-05）

## 范围与结论
本轮只实现离线m04-s1.1合同及旧请求桥；不是完整V2、默认Web/SDK迁移、用户验收或独立审计。S1局部self_review通过，模块audit仍not_run；全回归结果以本轮results为准，不复用669/23/45证明新代码。

## 需求→实现→证据
| 需求 | 实现/可观察行为 | 合成证据 |
|---|---|---|
| 身份/来源/模型/语义绑定 | Binding精确匹配当前服务端快照；generation/auth版本/hash变化失效 | 10项owner/会话/task/模型/语义/auth/generation变更；3项source/version/schema变更 |
| 明确同意/用途最小化 | 布尔True精确校验，consent_ref/active/purpose重核，字段/引用/目录拒绝扩权 | 5项同意输入、7项撤权/用途/引用/候选变更及hash/purpose/scope专项 |
| 行/历史/秘密隔离 | 每层extra=forbid，引用类型白名单；投影无原问题、绑定身份、行/历史/摘要/SQL/Key/路径 | 36项六边界未知字段拒绝、精确投影金标准、legacy无原文桥 |
| 任务依赖有界 | 唯一节点/工件、依赖input对应、无环、自/未知依赖拒绝、每节点source/field声明 | 10项无效DAG；有效乱序三节点ratio合同只校验结构，未计算结果 |
| 预算不扩权 | 节点总和与grant上界、局部context容量、固定serial/no execution | 4项grant预算、3项节点总和、容量拒绝及no-execution专项 |
| 兼容已验收路径 | 未修改agent_contracts/routes/service/SDK runner或前端/生成OpenAPI | legacy序列化不变、现有全回归；没有新HTTP/MCP工具或动作 |
| 保密/费用/权限边界 | fixture仅synthetic命名；只新增独立合同/测试及本轮证据/计划/PRD/交接 | 无原图/PDF/私有定位/公司信息读取，未模型调用/安装/默认服务加载/ledger修改/commit/push |

专项84passed，额外12边界probe通过；probes.py与输出可复现。前两次专项失败分别为Literal[True]接受整数1及whole-model-before/strict JSON tuple兼容，修实现不改断言；保存失败摘要，不复制敏感诊断。进度测试26、PRD测试5、13模块65需求文档审计及Skill安装副本一致性通过。Skill未修改。错误的测试发现路径/CRLF混用diff失败也已如实记录及修正。

## 有意保留的门禁与限制
- ContextGrant是可信服务端快照合同，当前没有接入实际SourceStore/model catalog/semantic/auth/consent对象。不能让客户端传它获得权限；下一切片要从现有服务端记录组装并在每个入口重新核验。
- 槽位为候选引用，unit/grain/coverage/schema为合同引用。S2需批准目录/确定性日期/枚举/实际引用证据；S4需兼容性/比较期间/分母零值/可加性/加权公式及多工件QA。未把结构通过当业务正确。
- 4节点只本地Schema测试上限；不启动多Agent/线程/进程，不新增实际任务预算。token容量按序列化UTF8字节保守检查，非供应商token使用率/硬费用上限。全prompt/tool预算和D053真实预留仍由既有Harness负责。
- 合成金标准证明确定性合同行为，不是模型语义准确率、真实用户研究或数仓成功。模型、源数据、私有材料均未发送。
- 独立合同未加入公开API，不手改api.generated/OpenAPI。JSON Schema通过Pydantic生成于本轮evidence/schemas.json，仅供离线检查。
- 本轮不跑依赖默认服务的浏览器回归，不重启用户服务；23前端本轮是否通过由新完整非浏览器报告记录，45browser仅旧历史。V2 SDK合成集成/默认latest运行/真实Claude/生产/MVP均not_run。

## 下一步
M04-S1受控合成集成：从既有服务端任务记录组装grant/绑定并接入无执行的合同检查，测试撤权/澄清版本变化/旧确认失效及模型投影；不自动调用真实模型/扩大数据或费用。之后按S2→S3→S4与原M03-B/M05门禁继续。

## 本轮最终回归
`services/api/.venv/Scripts/python.exe scripts/check.py --module M04` 实际退出0：753backend/23frontend、types/build/pip通过；418.59秒后端运行。源码稳定检查通过，fingerprint `46bd1044130feb5332de708d52bbd38c16e1128cb6a926fae45e39769bbe3802`。完整证据：`project-control/modules/M04/evidence/20261105T055123Z/results.json`。本轮未跑browser/默认服务/真实模型；旧45browser仅历史。
