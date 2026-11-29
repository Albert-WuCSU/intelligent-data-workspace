# SDK自主选择已有工件桥 self_review（2026-11-06）

## 准确范围
Web SDK模型根据当前请求选择已有2–3个同会话/同semantic/source授权工件及一个固定合并操作，parent注册校验/构造serial≤4input→merge依赖/等待显式确认/QA回执发布。**不是自动发起新数据多查询或任意DAG**；新数据取数预算/同意/worker/授权须回原query主干。M04DO/not_verified未userdelivery，全S4新queryDAG尚未完成；已有人为复用不冒充本次模型工具桥，模型工具桥也不冒充新增SQL执行能力。

## 授权、合同与结果隔离
新固定list_existing_artifacts/propose_existing_merge仅server-config.asset_bridge真且Web mode允许，Skill1.0.9/toolserver1.0.4。模型不给owner/路径/权限/rows；工件列表只返回当前parent真实owner/conversation/modelsemantic/source允许的成功任务引用、已确认期间/维度/质量合同，最多3。不能检索其他会话/源、默认文件或公司资料。parent_s1 current grant与merge_service原record/metricfilters/schema/unit/grain/period/queryQApublication核验，不用model自签SHA或metadata颜色作为授权。

workspace_assets_v1单飞固定任务runtime request/response/status文件，16KiB/20requests/原有限tools/turn/token/wallclock；strict protocol/id/binding/operation/reference/field类型、response完备/QAreceipt，不可信输入额外owner/sql/key/history拒绝。文件父链link/junction安全检查复用slot桥；只有server计算的路径。等待确认不延长原任务总预算；错task/超时/取消/撤权拒绝不自动重试/改key引擎。

原已形成/确认SQLplan不可切merge，query confirmation不能批准merge，拒绝merge后parent不允许旧SQLconfirm绕权；SDK merge公布后不允许searchSemantic/query再次计划。当前query.submitted/UNKNOWN不重提。进程结束/超时把未确认pendingmerge取消，避免runner结束后仍对过期模型方案计算。

用户在实际merge panel核对顺序/period、勾mergeconfirmation后，parent原MergeService live元数据/inputs/授权/plan再验→算术/覆盖/分母QA→PUBLISHEDreceipt。SDK只拿mergeID/quality/receiptID，不拿业务values/rows；parent从自己的MergeService读取权威result，对result.mergeID/binding/model/version/usage/query权重回执再核，不采用runner或模型numbers。AgentTask.merged_result明确来源且sql_executed=false，原aggregate.result=None。撤权后read/get/listexpire清旧rows，不能继续当已验证数据。

## 实际检查与过程
SDK CLI/假Messages/原自有合成MCP inputs已在工具链跑list→modelpropose→server等待→userconfirm→QApublication，confirm/cancel/revoke3分支通过；5最初tests passed31.69秒，之后加强response完整/QA/禁fixtureMode/unknownID/已有SQLplan切换拒绝，40中间bridge+gate+原SDKtests passed81.26秒。首config补丁错误将value.get参数变3参数导致runnerstep0 FAILED，固定解析复跑成功；未放松语义/权限或增加timeout，保留失败安全codes。

前端3静态/type/schema检查通过，schema真源由Pydantic export和openapi-typescript相对路径生成，不手改。真实AgentTaskCard/mergepanel和临时FastAPI/Vite/真实CLI(fakeMessages)/syntheticMCP browserfixture验mode-confirm/result/nopnewSQL/移动无overflow（结果以最终browserexit为准）。初UIfixturewaitForFunction只等phase而不是完整merged_result，改显式poll同时等phase+result，没有改产品断言；运行截图后关闭浏览器仍有App遗留model_catalog轮询，route.fetch disposed异常，fixtureunrouteAll再close处理自有待结请求，不改业务轮询/忽略产品JS错误。临时servers最终收回、default8000/5173从未访问。

## 用户任务与未运行
业务连续对话/黑白主题/历史/真实pipeline不撤销；modelmerge待确认提示和SQL按钮分开，新panel载入model提案后仍强制checkbox，权威rows/QA/中文限制/来源receipt展示。没有把modelplanning当新取数执行或claim因果。UIfixture是开发合成走查不是真实用户研究/市场/生产成功。

真实Claude/defaultlatest调用与体验、新query多任务budget协调/任意依赖/跨源JOIN/完整S4/企业calendarcutoffenum管理/非UTC执行/生产MVP not_run，用户module验收/audit不能因当前step绿而自动关闭。未read原图PDF公司数据/私有位置、defaultledger/source或hostKey，未realfees/install/hosttools权限/默认重启/部署/commitpush。D083/084连续推进不授予新模型外发或收费；引用/period only在本次用户明确批准的question/必要合同范围，无结果行/完整history回模型。

下一步剩余M04真实门禁与新query多任务规划仍独立记录：先按预算/授权合同完成syntheticqueryDAG协调，不能静默追加实际model调用或来源；真实SDK/Claude/默认Web与用户验收需用户安全配置产品Key并明确许可，D053不reset。

## 最终CHECK
`services/api/.venv/Scripts/python.exe scripts/check.py --module M04`实际exit0：983backend（8new assetbridge测试）/26frontend/types/build/pip/source-stability通过，682.81秒。fingerprint `014facad6544069a4a9208cff975a2b6cda4b92475672fd81b3ce32fc0fb7ff9`；`project-control/modules/M04/evidence/20261106T025759Z/results.json`。7实际React/SDKCLI/临时API/fakeMessages/syntheticMCP UIchecks passed，截图视觉复核/所有自有临时服务停止。S4-A2有限已有工件SDK桥局部self_review通过；不是新queryDAG或整个M04完成；真实provider/defaultlatest/user验收/生产MVP仍not_run。
