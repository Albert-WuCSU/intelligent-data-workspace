# S2离线解析与工程双图 self_review（2026-11-05）

## 范围和结论
本切片实现S2-A/B离线合同和D082本机工程双图，不是完整S2/V2、SDK自然语言解析/新投影实际消费、生产或用户验收。模块M04仍DO/not_verified，audit not_run；self_review不是独立审计。

## 需求→实现→检查
- 时间明确性：reference_now必须aware；显式时区/批准日历/受信截止上限。没有主机日期/时区/工作日/周界/币种猜测。自然日UTC边界尊重23/25小时DST，闰年/跳过日/溢出/缺槽/超截止无静默截断。只明示range/today/yesterday/last_complete_days，完整周/月/营业日/语句提取尚未实现。
- 目录落地：批准目录版本/evidence、明确枚举parent；多个候选澄清、未知或跨scope候选停止，不借公开常识或相似度创建业务口径。提案不能提供证据自证。可信目录/日历尚需S2-C接实际S1服务授权范围。
- 输出完备性：resolved时间/slot必须有完整边界/版本/证据；不允许用空结果结构包装成功。代码没有执行器/任意SQL/模型/新增依赖/嵌入调用。
- 35时间/目录合成测试通过；7图表合同/loopback测试通过，含错误状态、缺证据/源变化、无用户验收不发光、脱敏投影、脚本转义/越界引用/只开放图表路由、刷新保存快照。
- 7浏览器走查通过，两图/模块详情/快照标签/黑白主题/手机无横向溢出/无脚本异常；使用独立file页面和已安装Chrome，未操作业务默认API。截图人工视觉复核：层次、四已验收模块荧光、M04蓝边无荧光、已检查步骤绿色、未完成灰；图表非真实用户研究。
- 模块和步骤不混淆：绿步骤需done+passed+SHA+scope源码一致；模块需closed+delivery记录+audit证据。本机有限范围与仍pending历史/生产门禁显式区分。当前10个M04可观察步骤不是完整项目百分比。
- 持续更新：进度档案唯一真源，layout仅映射。每次checkpoint生成离线页；用户启动loopback页每3秒刷新并保存快照。无GitHub Pages/push、网络CDN、工件或原始progress目录开放。源码清单只含模板/布局/启动器，不含动态index/status，防进度元数据循环污染代码证据。

## 过程与安全
初始S2 12失败/17通过因通用Ref不能表达合法IANA时区，增加专用受限ZoneName并保持S1 Ref，断言未放宽。29/35等中间通过保留。浏览器原按per-user位置找Chrome失败，实际Program Files安装已确认，明确executablePath复跑，无下载/安装或跳过断言。

导出器只白名单工程状态/作者通用标签/日期，排除历史、决策原话、owner、地址、Key、业务数字/结果行与保密资料/私有定位。图表测试档案完全独立合成，不复制真实项目工作历史进fixture。未读默认数据/ledger/宿主认证或原始材料，未新模型/收费/安装/扩权/默认服务重启/部署/commit/push；D053不reset。

## 后继门禁
S2-C需可信来源与版本绑定的日历/TimeMeaning/cutoff/目录证据→S1 grant/Harness，缺截止或日历则澄清；再接已批准SDK工具路径并自动QA/receipt。完整V2、默认latest、真实Claude、生产/MVP仍not_run，S3/S4/M03-B/M05原顺序不跳过。

## 最终CHECK
完整命令`services/api/.venv/Scripts/python.exe scripts/check.py --module M04`退出0：814backend（含35 S2离线+7图表合同）/23frontend/types/build/pip/source-stability全部通过，后端377.78秒。fingerprint `06eda066e39fa6ac93168a90ee0c9ae3bd4bdf48e3c022ddcdb37c6310977512`，证据`project-control/modules/M04/evidence/20261105T065546Z/results.json`。图表7浏览器场景及5项真实loopback页检查（同源网络/实时轮询/四验收模块/四已检查步骤/无JS错误）通过。独立预览服务已关闭，默认8000/5173未操作。7图表浏览器不是45业务浏览器回归，后者本轮not_run。S2-A/B与双图局部self_review通过，S2-C/defaultlatest/真实Claude/生产/MVP继续not_run。
