# 滨江创意文化中心 · 概念方案设计成果

本目录是“建筑概念方案设计技能”的完整示例输出，可直接用于方案汇报演示。

## 推荐直接打开

- 标准化汇报 PPTX：`presentation/design_report.pptx`（41 页）
- 离线网页成果页：`presentation/report.html`（双击打开，可打印为 PDF）
- 无限画布：`canvas/index.html`（双击打开，可平移缩放、拖拽卡片、贴便签、画线、连线）

## 三个方向

| 编号 | 方案名 | 核心思路 | 视频 |
| --- | --- | --- | --- |
| A | 曲水云院（综合推荐） | 围合院落 + 中央水院 + 月洞门，新江南气质 | `directions/A/film/design_film.mp4` |
| B | 双翼叠台 | 双翼板式 + 退台露台 + 下沉花园连桥 | `directions/B/film/design_film.mp4` |
| C | 创意聚落 | 小体量聚落 + 创意主街 + 口袋庭院 | `directions/C/film/design_film.mp4` |

每案包含：A3 图纸 15~17 张（总平、地库、各层、屋顶、四向立面、两个剖面），效果图 5 张（2 鸟瞰 + 3 人视），设计演示视频 1 支，合规校核表与方案说明。

## 数据与过程

- 任务书：`brief.md`；解读：`analysis/brief_analysis.md`；待确认问题：`analysis/open_questions.md`
- 策略：`strategy/strategy.md`；主创讨论：`workshop/discussion.md`
- 比选：`comparison/comparison.md`、`comparison/comparison_chart.png`
- 阶段状态：`state.json`

## 重跑方式

```powershell
python ..\..\.trae\skills\arch-concept-design\scripts\arch.py run . --brief brief.md --name "滨江创意文化中心"
```

注意：以上命令为示意，建议在工作区根目录使用完整脚本路径运行；所有成果属于概念方案深度，不替代正式报建审查。
