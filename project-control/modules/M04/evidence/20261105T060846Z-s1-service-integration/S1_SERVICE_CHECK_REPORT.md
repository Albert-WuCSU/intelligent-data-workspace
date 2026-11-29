# M04-S1 服务集成 self_review（2026-11-05）

## 范围
本轮将S1合同接入SDK服务的真实记录和治理入口；不是完整V2/语义解析/用户研究/生产认证，M04 audit仍not_run。局部结论以最终源稳定回归为准。

## 实现与检查
- `sdk_s1_context.py`只从开发身份、当前SourceStore/SemanticStore/model catalog与任务记录生成grant。批准的实际消费单源/字段/语义目录受限，不从用户JSON或runner文本接收权限。当前授权fingerprint是本机状态摘要，不伪称企业策略版本。
- owner/conversation/task/generation/model config/semantic state/hash/source version/schema/明确同意及撤权逐次检查。旧空conversation仅task:id隔离，不改变旧API或建立跨任务记忆。
- 用批准语义实际使用字段的opaque引用，不发送字段名/单位正文/问题原文/澄清原文/历史/结果行/秘密/路径。原SDK受同意的question/metric输入不扩大；新的S1 projection和grant仍只在后台验证，不追加模型prompt，也没有解引用工具。
- start的S1验证先于预算预留；失败不增加预留或worker。config写入前/原confirm与clarify实际metadata复核后再验，复用一次describe。18/19服务专项分别验证预预算、现场metadata drift、撤权、身份/版本、澄清/预算幂等及旧回执拒绝；实际SDK CLI与合成MCP由完整既有测试覆盖。
- 澄清已同意回答更新request/answer hash与consent引用，旧bundle失效；旧plan hash、SQL、confirmation清空并tombstone，迟到旧state不复活确认。复核期间撤权在文件写入前再核，旧回执发布明确拒绝。预算、task ID、旧UNKNOWN不重提保持。
- 单节点context-contract plan使用operation=explain/执行资源0、unit/grain/coverage=unresolved；不包装为已解析查询或实际复杂结果，真实S2/S4落地和算术仍待实现。内部8192字节保守投影容量在既有200K任务上界内；没有新增模型输入或实际收费预留。
- 现有业务聊天、黑白主题、历史、真实pipeline、确认与QA/receipt结果不改变；固定上下文错误有重新核对授权口径的下一步。API响应和生成OpenAPI/前端文件未改变。局部回滚可撤内部helper与gate，不删已有证据/数据/预算。

## 失败/修复与证据
初始14新fixture失败/84合同通过：同步build_app内部asyncio.run在运行事件循环下冲突；fixture移到asyncio.to_thread修复，生产代码/断言未放宽。中间98/101/102专项实际passed保留。首次完整770后端/23前端/types/build/pip通过，但自审补强期间source变化，source-stability失败，标stale，不作当前证据；最终代码冻结后重新完整检查。

原SDK文件CRLF保留以保持窄diff；默认git diff-check报新增CR，记录原结果，临时`-c core.whitespace=cr-at-eol`复核通过且独立空格/tab probe通过，未写Git配置/忽略其他空白。进度26/PRD5、13模块65需求与安装Skill副本检查通过，未修改Skill。

## 未运行与限制
默认运行版本/浏览器本轮、真实Claude/真实网关调用、生产身份与SQL、整体MVP/user acceptance not_run。合成测试不等于真实经营/因果/用户研究。未读取默认数据/账本/宿主Key或原图/PDF/公司保密信息/私有定位，未安装/收费/扩大权限/部署/重启默认服务/commit/push；D053不reset。

## 下一步
按D080进入S2确定性时间与批准目录槽位最小离线切片；显式reference_now/timezone/calendar_version/data_cutoff，歧义澄清，不默认地域/周界/工作日，先合成金标准，再受控集成。S3/S4与原M03-B/M05顺序、真实外发/预算许可继续保留。

## 最终结论
S1局部self_review通过。完整非浏览器回归实际退出0：772backend（含19服务专项+84合同）/23frontend/types/build/pip/source-stability全部通过；后端371.30秒，fingerprint `22ed0d6b8a55432f3320512120585f7c8652a789707784e1e2efd752a06c0a2b`。证据：`project-control/modules/M04/evidence/20261105T061409Z/results.json`。这是SDK CLI/假网关/真实合成MCP的本机回归，非真实模型调用；browser/default latest/真实Claude/生产/MVP继续not_run。初始770/source-changed完整回归stale保留，不复用为当前证据。
