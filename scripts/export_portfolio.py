"""Export authored portfolio visuals and an offline, sanitized progress snapshot.
No product API, runtime data, model calls or hosting. Uses existing checked_step gates.
"""
from pathlib import Path
import argparse
import hashlib
import importlib.util
import json
from html import escape

ROOT = Path(__file__).resolve().parents[1]

def svg(width, height, body):
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}"><defs><filter id="glow"><feGaussianBlur stdDeviation="8"/></filter></defs><rect width="100%" height="100%" rx="24" fill="#0b1120"/><g font-family="Segoe UI, Microsoft YaHei, sans-serif">{body}</g></svg>'

def text(x,y,value,size=16,color="#dce5f4",weight=400):
    return f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-weight="{weight}">{escape(str(value))}</text>'

def card(x,y,w,h,title,subtitle,color="#4a6288"):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="#131e30" stroke="{color}"/>'+text(x+22,y+34,title,18,weight=600)+text(x+22,y+62,subtitle,13,"#9db0cb")

def export(root=ROOT):
    root=Path(root).resolve()
    spec=importlib.util.spec_from_file_location("portfolio_dashboard",root/"scripts/project_dashboard.py")
    dashboard=importlib.util.module_from_spec(spec);spec.loader.exec_module(dashboard)
    snapshot=dashboard.generate(root)
    target=root/"docs/portfolio";assets=target/"assets";assets.mkdir(parents=True,exist_ok=True)
    banner=text(55,53,"AI PRODUCT MANAGEMENT × GOVERNED DATA AGENT",13,"#bfff70",600)
    banner+=text(55,128,"智能问数",52,weight=700)+text(56,167,"Intelligent Data Workspace",22,"#aabbd4")
    banner+=text(55,218,"把业务问题，变成有口径、有来源、有证据的数据结果。",21)
    banner+=text(55,265,"真实 Web 应用 · Claude Agent SDK · Skills · 服务端治理",14,"#aabbd4")
    banner+=card(780,54,320,76,"01  ASK","业务直接表达问题，不必先写 SQL")
    banner+=card(780,144,320,76,"02  CLARIFY","Agent 探索授权信息，必要时确认")
    banner+=card(780,234,320,76,"03  VERIFY","实际执行 → 自动 QA → 回执证据")
    banner+=text(55,314,"持续开发中的产品作品 / 非生产系统 / 上述为目标用户路径",12,"#7f95b4")
    (assets/"hero.svg").write_text(svg(1160,360,banner),encoding="utf-8")
    arch=text(45,50,"产品架构｜模型负责探索，服务端负责边界",27,weight=650)
    arch+=text(45,79,"目标职责图，不是全量实现证明；虚线区为规划，有限本机能力与生产能力分开验收。",14,"#9db0cb")
    arch+=card(45,110,1070,80,"会话工作台","自然语言问题 · 可选任务附件 · 模型选择 · 连续澄清 · 正文与可查证据")
    arch+=text(490,222,"↓ 请求意图 / 任务上下文",14,"#bfff70")
    arch+=card(45,245,315,90,"模型服务","授权模型目录 / API / 用量与估算预算")
    arch+=card(380,245,400,90,"Claude Agent SDK ＋ 产品 Skills","能力适用性 → 按需加载 → 有界任务规划", "#7daaff")
    arch+=card(800,245,315,90,"语义与知识","批准口径 / 元数据 / RAG 后续适配")
    arch+=text(65,375,"L1 标准指标",16)+text(335,375,"L2 审核主题",16)+text(595,375,"L3 授权元数据 / SQL",16)+text(895,375,"L4 知识咨询",16)
    arch+=text(45,403,"路线先判断适用性，不机械跑完四层；未接能力明确拒绝或澄清，不猜企业默认值。",13,"#9db0cb")
    arch+=card(45,433,1070,86,"服务端治理 Harness","主体与权限 · 模型/语义/来源版本 · 用户确认 · SQL 检查 · 预算 · 幂等与未知结果保护", "#bfff70")
    arch+=text(515,549,"↓ 治理 MCP / adapters",14,"#bfff70")
    arch+=card(45,567,515,80,"授权数据与真实执行","已有受控本地来源 / 审定 MCP；企业仓库另核授权")
    arch+=card(580,567,535,80,"自动质检与回执发布","真实结果 / QA / 来源与限制；数据行不默认回模型")
    arch+='<rect x="45" y="674" width="1070" height="70" rx="14" fill="none" stroke="#7f95b4" stroke-dasharray="7 5"/>'
    arch+=text(65,706,"后续：统一临时表 · 授权 RAG · 正式资产与历史 · 图表与报告 · 分析 / 归因",16)
    arch+=text(65,729,"D086 默认无预选口径 / 选源 UI 及配套服务端改造待实施；正式部署、身份与生产隔离未交付。",12,"#9db0cb")
    (assets/"architecture.svg").write_text(svg(1160,780,arch),encoding="utf-8")
    # Existing exporter contains only authored labels and whitelisted statuses.
    # Disable every fetch/refresh branch in the distributable; it is a snapshot, not a service.
    html=dashboard.render(snapshot,root)
    start=html.index("render();el('sync').textContent=")
    html=html[:start]+"render();el('sync').textContent='发布快照 · REV '+snapshot.revision;\n</script></body></html>"
    assert "fetch(" not in html and "setInterval(" not in html
    (target/"progress.html").write_text(html,encoding="utf-8")
    (target/"progress-snapshot.json").write_text(json.dumps(snapshot,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    # Whitelisted, visually reviewed screenshot from owned synthetic integration only.
    source=root/"project-control/modules/M04/evidence/20261106T054411Z-sdk-new-query-batch/batch-desktop.png"
    (assets/"workspace-synthetic.png").write_bytes(source.read_bytes())
    manifest={"kind":"portfolio_export","revision":snapshot["revision"],"accepted_local_modules":snapshot["accepted_modules"],"checked_steps":snapshot["done_steps"],"listed_steps":len(snapshot["steps"]),"scope":"authored generic visuals + sanitized progress + visually reviewed synthetic UI; no hosting or model calls","screenshot_source_sha256":hashlib.sha256(source.read_bytes()).hexdigest()}
    (target/"export-manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(manifest,ensure_ascii=False))
    return manifest

if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("--root",default=str(ROOT));args=parser.parse_args();export(args.root)
