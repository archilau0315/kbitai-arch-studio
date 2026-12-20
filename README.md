# KBITAI 工作区说明

本工作区已完成一套可复用的“建筑概念方案设计技能”，并用一个虚拟的“滨江创意文化中心”项目从头到尾跑通，形成可以直接用于汇报的完整示例成果。

## 当前阶段：项目开发计划对齐（2026-12-20）

基于《开发设想.docx》与已完成的 V1 成果，已编制《建筑概念方案设计智能工作室 · 项目开发计划》，并于 2026-12-20 完成方向对齐（本地优先工作台 / 先保完整闭环 / 14 周标准节奏 / AI 全包研发 + 用户验收），并写入产品定位与四条核心原则；**待主创设计师最终确认启动日期后，再进入阶段 1 开发**。

- [项目开发计划 V0.3 原则对齐稿（Word 版）](computer:///g:/Archilau/Aidev/kbitai/项目开发计划_v0.3.docx)
- [项目开发计划 V0.3 原则对齐稿（Markdown 源稿）](file:///g:/Archilau/Aidev/kbitai/项目开发计划_v0.3.md)
- 历史版本：[V0.2 Word](computer:///g:/Archilau/Aidev/kbitai/项目开发计划_v0.2.docx) ｜ [V0.1 Word](computer:///g:/Archilau/Aidev/kbitai/项目开发计划_v0.1.docx)
- 核心定位：应用是 **AI 辅助助手**，绝不替代用户决策；关键结论与方案均标“AI 建议”，用户确认后生效；无限画布以人机协作为核心，用户可在任意位置随时提意见，AI 严格按实时指令调整；所有 AI 生成内容均可编辑、可覆盖（详见计划 1.6、3.8）。
- 计划要点：8 个阶段（0~7）、约 12 周净开发 + 1 周春节/机动缓冲（示例 2027-03-31 发布产品首版 V1.0）、P0/P1/P2 优先级、18 条风险应对（含 AI 越权、覆盖用户修改、标识不清 3 条新风险）、16 条最终验收项。
- 下一步：请确认“按 V0.3 执行”及启动日期（无调整则默认 2026-12-24），随后启动阶段 1。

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
