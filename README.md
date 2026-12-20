# KBITAI 工作区说明

本工作区已完成一套可复用的“建筑概念方案设计技能”，并用一个虚拟的“滨江创意文化中心”项目从头到尾跑通，形成可以直接用于汇报的完整示例成果。

## 当前阶段：阶段 1 已开工（2026-12-20）

主创设计师已确认“开工”，按计划推进阶段 1（本地优先工作台底座 + 模型网关 + 分步确认）。计划文档与对齐结论见：

- [项目开发计划 V0.3 原则对齐稿（Word 版）](computer:///g:/Archilau/Aidev/kbitai/项目开发计划_v0.3.docx)
- [项目开发计划 V0.3 原则对齐稿（Markdown 源稿）](file:///g:/Archilau/Aidev/kbitai/项目开发计划_v0.3.md)
- 核心定位：应用是 **AI 辅助助手**，绝不替代用户决策；关键结论与方案均标“AI 建议”，用户确认后生效；画布以人机协作为核心；所有 AI 内容可编辑、可覆盖（详见计划 1.6、3.8）。
- 计划要点：8 个阶段（0~7）、约 12 周净开发 + 1 周春节/机动缓冲、P0/P1/P2 优先级、18 条风险应对、16 条最终验收项。

### 本地工作室（阶段 1 第一批可用功能）

启动方式（仅在本机运行，不对外网开放）：

```powershell
python studio.py            # 自动打开浏览器，默认 http://127.0.0.1:8765/
python studio.py --port 8766 --no-browser
python -m studio.selftest   # 阶段 1 自检（26 项，当前全部通过）
```

已完成的第一批功能：

- **本地工作台**：项目列表、新建项目（粘贴任务书或载入示例任务书）、项目详情与成果预览（PPTX / HTML / 无限画布 / 比选说明等一键打开）。
- **分步执行与确认闸门**：把 V1 全流程登记成 9 个小步骤；其中解读任务书、设计策略、主创讨论、方案与比选、汇报文件 5 个关键步骤完成后会停下来等待确认。全部 AI 结论先标“AI 建议（待确认）”，用户点确认后才继续并变为“已确认（用户）”；可填写确认意见、否决并停止、或中途停止任务。
- **模型设置**：支持 OpenAI 兼容接口（OpenRouter、主流厂商兼容地址、本地 Ollama 等）；API Key 用 Windows 系统加密（DPAPI）保存在本机 `settings/`（不进 Git），界面只显示尾号；支持测试连接、设为默认、删除。断网或无模型时仍可用 V1 离线引擎出图。
- **环境自检页**：检查 Python、Pillow、浏览器、ffmpeg、知识库、本机加密与模型配置状态。
- **模块拆分**：`studio/` 下按路径、存储、加密、模型网关、项目、会话、技能、任务、服务、自检拆成小模块；入口为 `studio.py`。

下一步（阶段 1 剩余）：在界面完整实测 9 步全流程、补齐 AI 员工对话与演示，然后进入阶段 2。

## 一、技能位置

- 技能目录：`.trae/skills/arch-concept-design/`
- 入口文档：[SKILL.md](.trae/skills/arch-concept-design/SKILL.md)
- 技能说明：[README.md](.trae/skills/arch-concept-design/README.md)
- 环境检查：

```powershell
python .trae\skills\arch-concept-design\scripts\arch.py doctor
```

## 二、示例项目成果（滨江创意文化中心）

项目目录：`projects/riverfront-creative-center/`

| 成果 | 文件链接 |
| --- | --- |
| 标准化汇报 PPTX（41 页） | [design_report.pptx](computer:///g:/Archilau/Aidev/kbitai/projects/riverfront-creative-center/presentation/design_report.pptx) |
| 离线网页成果展示页 | [report.html](computer:///g:/Archilau/Aidev/kbitai/projects/riverfront-creative-center/presentation/report.html) |
| 无限画布（可拖拽/标注/缩放） | [canvas/index.html](computer:///g:/Archilau/Aidev/kbitai/projects/riverfront-creative-center/canvas/index.html) |
| 方案比选说明 | [comparison.md](computer:///g:/Archilau/Aidev/kbitai/projects/riverfront-creative-center/comparison/comparison.md) |
| 推荐方案 A 说明 | [summary.md](computer:///g:/Archilau/Aidev/kbitai/projects/riverfront-creative-center/directions/A/summary.md) |

### 三个设计方向

| 编号 | 方案名 | 核心思路 | 演示视频 |
| --- | --- | --- | --- |
| A | 曲水云院（推荐） | 低层围合院落 + 中央水院 + 月洞门，白墙木格栅灰瓦的新江南气质 | [A 视频](computer:///g:/Archilau/Aidev/kbitai/projects/riverfront-creative-center/directions/A/film/design_film.mp4) |
| B | 双翼叠台 | 南北双翼板式 + 退台露台 + 中央下沉花园与连桥，云白铝板的现代气质 | [B 视频](computer:///g:/Archilau/Aidev/kbitai/projects/riverfront-creative-center/directions/B/film/design_film.mp4) |
| C | 创意聚落 | 多个小体量沿创意主街分布 + 口袋庭院，红砖与耐候钢的工业记忆 | [C 视频](computer:///g:/Archilau/Aidev/kbitai/projects/riverfront-creative-center/directions/C/film/design_film.mp4) |

每个方案均包含：总平面图、地下一层平面图、各层平面图、屋顶平面图、四向立面图、两个剖面图（共 15~17 张 A3 图纸）、2 张场地鸟瞰 + 3 张关键空间效果图、设计演示视频、合规校核表与方案说明。

### 过程文件

- 任务书解读：`analysis/brief_analysis.md`、`analysis/open_questions.md`
- 场地分析图：`analysis/diagrams/site_analysis.png`
- 设计策略：`strategy/strategy.md`、`strategy/diagrams/strategy_framework.png`
- 主创讨论：`workshop/discussion.md`
- 过程总览画布：`canvas/index.html`

## 三、知识库

- 位置：`.trae/skills/arch-concept-design/knowledge/kb.json`
- 目前 47 条，覆盖规范标准、设计原理、类型策略、案例参考、材料构造、气候地域、表达汇报、经验复盘。
- 常用命令：

```powershell
python .trae\skills\arch-concept-design\scripts\arch.py kb stats
python .trae\skills\arch-concept-design\scripts\arch.py kb search "滨水 院落 文化"
python .trae\skills\arch-concept-design\scripts\arch.py kb add --category lesson --title "新经验" --summary "一句话摘要" --content "要点一"
python .trae\skills\arch-concept-design\scripts\arch.py kb export --out .trae\skills\arch-concept-design\knowledge\kb.md
```

## 四、一键重跑

```powershell
python .trae\skills\arch-concept-design\scripts\arch.py run projects\riverfront-creative-center `
  --brief .trae\skills\arch-concept-design\examples\riverfront-creative-center\brief.md `
  --name "滨江创意文化中心" --directions 3 --rounds 3 --workers 3
```

## 五、说明与边界

- 自动产出的图纸、指标与合规提示属于**概念方案深度**，用于方向判断和汇报，不替代报规、消防、日照、交通、施工图等正式审查。
- 汇报 PPTX 已通过结构校验，建议在 PowerPoint 或 WPS 中打开抽查一次字体换行。
- 详细调试记录见 [debug_log.md](debug_log.md)。
- 技能维护与扩展方法见 [技能 README](.trae/skills/arch-concept-design/README.md)。
