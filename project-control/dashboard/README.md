# 架构与进度航图

双击项目根目录 `view-project-progress.cmd`：打开独立的本机只读页面（127.0.0.1:8765），每3秒从progress状态自动刷新。关闭启动窗口或Ctrl+C停止；不修改8000/5173应用，不调用模型/数仓、不部署。

也可只生成离线快照：

```powershell
services/api/.venv/Scripts/python.exe scripts/project_dashboard.py
```

然后打开同目录index.html。file模式为快照，不冒充实时同步；更新后重新打开。GitHub未来可以承载该文件，但本次没有Pages部署/commit/push。

## 更新约定
- 状态真源只用project-control/progress.json；照常通过progress.py checkpoint保存，不手改图上颜色。
- M04步骤定义在layout.json：items绑定实施项，tests绑定真实检查，source_paths用于对照检查时sources.json。步骤必须实施done、检查passed/exit0、证据SHA有效、对应源码仍匹配才变绿；缺证据/源变化标需复核。
- 模块荧光必须closed、真实delivery决策、audit pass且证据有效，不能因为所有当前implementation_items done就自动验收。
- 已验收是原批准的本机有限范围，旧历史/扩展pending项、真实Claude/生产/MVP发布门禁不被涂绿。图不提供生产验证或因果证明。
- layout只写行业无关标签/模块/步骤映射。严禁复制原图/PDF、公司业务信息/数据/水印/私有定位。导出器只白名单化ID、枚举状态、计数和时间，不导出原始notes/decision/history/owner/秘密/地址/数据。
- 每次项目checkpoint后运行生成命令；实时页直接读取最新档案。未来增加步骤只增layout定义并登记对应证据，不更换权威状态。

新架构图与进度图是独立工程看板，不替换已验收的业务会话工作台。
