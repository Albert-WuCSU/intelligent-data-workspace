# S4授权工件/复用UI self_review及M04结案门禁（2026-11-06）

## 本轮准确范围
当前session的已发布SDK查询→服务端工件注册/句柄→有界TaskPlan→明确人工计算确认→原MCP schema/current授权复核→安全合并算术/新QA/发布回执→真实React结果表。不是生产资产服务或模型自主多查询/多工件SDK工具桥。M04 audit/userdelivery仍not_run，不能仅因用户说“推进完”自动验收或关闭。

## 注册/计划与权限审计
只接受已有SDK task IDs，原record必须SUCCEEDED/sql_executed/result/有效query+QA+publication/owner/conversation/currentmodelsemanticsource/generation/consent有效；数据从服务端原MCP后台结果取得，不从客户端result/ACL/Python/SQL生成。明确UTC timeMeaning与半开区间，完整批准metric定义+filters、table/schema/grain/dimensions/unit在原scope内；sameID或同单位不认证不同metric/口径可比。当前仅same-metric完整语义兼容/明确period，不把全表猜成任意期间。

任务最多2–3输入+1merge输出，总≤4node、serial，原TaskPlan.execution_enabled=false表示不授权新SQL/model；所有注册/合并内存60cap、固定owner与generation，plan/request hashing/输入handles/provenance稳定。请求同ID幂等、changedIDs/formula冲突；plan.model_copy/节点/source/owner/generation/hash变更再次严格解析拒绝。数据冻结tuple+完整fingerprint，并与原实时记录指纹比对。不是用户可自签SHA批准资产。

确认仅精确boolean true，先等每input实际MCP describe复核，再重核取消/撤权/原record/result/计划，拒绝await期间取消或已失效发布。合并没有重新执行SQL/model或预算finish/reserve动作；读取SUCCEEDED后发现owner/版本/同意撤回会EXPIRED并移除旧rows/receipt。结果只相邻无gap/overlap且可加sum，等长分离comparison/sameperiod ratio，质检与输入fingerprints/result_hash/planhash后publish。失败不能将QAFAIL/UNKNOWN或截断值洗成成功，NULL输入不伪填0。

## 产品路径
已有成功SDK/明确period/非空conversation才出现比较panel，用户点击本会话候选/选另一任务/操作顺序→核验口径→另勾同意→计算并显示权威表、质量、限制、来源回执。无JSON编辑器、无模型“已经取数”模拟，旧黑白主题/历史/实际pipeline/结构报告保持。候选空说明先完成授权查询，不主动发起新SQL/模型/费用；UI不落rows进localStorage，未知HTTP结果保留requestID与状态读取。操作名/QA限制为中文，不拿交通灯或标准路径当因果证明。

## 证据与失败修复
17service+31offline48专项passed、2前端render/types passed；6实际React挂载/临时FastAPI/synthetic MCP browser checks passed，真实两个已查询period合并11325。无默认数据/服务，Vite/API随机loopback端口仅本fixture，子进程最终收回。前端类型来自Pydantic export+openapi-typescript，相对项目路径（Windows Unicode absolute URL编码工具失败不手改生成代码）。FastAPI先将JSON变list，与strict tuple不匹配导致14pass/1httpfail，字段级validator仅允许合法JSON array→tuple且保留严格Refs/extra拒绝，confirm1/'true'不放行。浏览器测试初ReactDOMdefault与随机Origin转发错误修fixture，不改产品Origin/认证policy；已有实际测试不改成mock假成功。

Schema/API增加merge路径是兼容扩展；M01/M02/M04-A/M03原accepted本机scope不重建、不擅自撤验收。实际UI组件types/完整frontend/临时APIbrowser受影响检查，默认latest加载/真实用户体验未验证。

## M04不能当前结案的真实事实
1. sdk-real-gateway / 最新真实DeepSeekWeb / 连续对话体验/defaultlatest仍required not_run，旧failed真实运行原样保留。产品专用Key与当前测试/启用及有限费用剩余须用户安全提供确认，不继承host凭证、不reset D053、不从历史余额推断当前预算；本轮没有实际收费许可。
2. 当前新S4是明确人工选择已有结果，SDK自主多结果task/asset tool bridge（m04-s4-tasks/m04-s4-merge整体）、真实工件server持久/撤权/企业授权、calendarcutoffenum提供者/非UTC执行/fullV2尚未完成。不能将本切片测试替代这些整体要求，更不能通过删除或required=false关闭门禁。
3. 已有M04 PRD/A3/企业L3/知识与完整multi-source范围与下一M03-B/M05来源授权/持久保留范围交错，须保留边界/后继，不为了“做完”自主安装/启企业源/生成新业务定义/任意SQL/JOIN/Python权限。
4. 模块关闭最终需要当前cycle audit pass、用户真实delivery验收、范围内required tests证据及明确延期审批。用户连续推进请求不是验收，AI self_review不独立审计；当前module.verdict不改pass、activeModule不跳到M05。

## 后继动作
先完成本轮完整源稳定回归和双图。继续已批准可编码的SDK自主task桥需要保持同样工具/调用安全，不能称本轮已经实现。真实M04验收需要用户安全配置产品model/明确费用与实际范围并进行新版Web体验（不聊天提供Key/业务行）；未获操作许可不能自行默认重启/读来源/收费。如果用户仅验收本机已有查询与人工复用切片，需独立有限scope/补验责任和条件登记，不自动接受此选择。本轮未部署/commit/push或改生产/账本/保密文件。

## 最终CHECK与残留风险
完整`services/api/.venv/Scripts/python.exe scripts/check.py --module M04`实际退出0：975backend（17merge service+31offlinegold在其中）/25frontend/type/build/pip/source-stability通过，619.04秒，fingerprint `e46d0a54825d540259a4c72483d093e996ea6689314ac113d4a4683ac6c18c1d`；证据`project-control/modules/M04/evidence/20261106T023151Z/results.json`。本轮6真实React/临时API/MCP browser场景再次通过并截图视觉核验。首974pass/1uploadfail同源码失败历史有效保留；18上传专项+最终全检查均通过，但原因未证实，未擅改upload/timeout/断言，不宣称该间歇根因已彻底解决。局部S4 session/reuse self_review通过，不是全M04结案或SDK自主多查询/真实用户研究。
