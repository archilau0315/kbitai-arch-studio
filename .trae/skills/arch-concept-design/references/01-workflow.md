# 工作流与阶段检查表

本技能覆盖“任务书 → 解析 → 知识库依据 → 策略 → 主创讨论 → 多方案 → 图纸与效果图 → 视频 → 汇报 → 无限画布”的全流程。所有阶段都读写同一个项目目录，前一阶段的 JSON 是后一阶段的唯一数据源，避免多次出图口径不一致。

## 目录结构

```
<项目目录>/
  brief.md                    任务书（可放 md/txt/json/docx/pdf）
  state.json                  阶段进度与产物路径
  analysis/
    brief_analysis.json       解析结果（唯一设计输入）
    brief_analysis.md         可读版解读
    open_questions.md         待确认问题
    diagrams/site_analysis.*  场地分析图
  strategy/
    strategy.json             策略框架
    strategy.md
    selected_knowledge.json   本次引用的知识
    diagrams/strategy_framework.*
  workshop/
    workshop.json             三轮讨论与方向种子
    discussion.md
  directions/A|B|C/
    direction.json            体量、指标、功能分配、合规、得分
    compliance.json/.md
    summary.md                方案说明
    diagrams/concept_generation.*
    drawings/*.svg + png/     总平、地库、各层、屋顶、立面、剖面
    renderings/*.svg + png/   两张鸟瞰、三张关键空间效果图
    film/design_film.mp4      设计演示视频、poster、film.html
    manifest.json             该方案图纸/效果图清单
  comparison/
    comparison.json/.md       比选与推荐
    comparison_chart.*
  presentation/
    design_report.pptx        标准化汇报 PPTX（16:9）
    report.html               离线 HTML 成果展示页
    assets/                   汇报引用图片与视频
    manifest.json
  canvas/
    index.html + data.js      无限画布
    thumbs/                   卡片缩略图
    manifest.json
  diagrams/manifest.json      全部分析图清单
```

## 阶段与完成标准

| 阶段 | 命令 | 产物 | 通过标准 |
| --- | --- | --- | --- |
| 0 环境检查 | `arch.py doctor` | 终端报告 | Python 3.10+、Pillow、浏览器可用；ffmpeg 可选 |
| 1 任务书解析 | `arch.py parse` | `analysis/` | 项目名、用地、计容、FAR、密度、绿地、限高、层数、退线、停车、功能配比均有值；缺失项进入待确认清单 |
| 2 策略生成 | `arch.py strategy` | `strategy/` | 愿景、4 个核心矛盾、6 大策略、空间结构、设计规则、知识引用齐全 |
| 3 主创讨论 | `arch.py workshop --directions 3 --rounds 3` | `workshop/` | 至少 2 个、推荐 3 个差异化方向；每方向有叙事、空间手法、优缺点、风险、评分 |
| 4 方案设计 | `arch.py design` | `directions/`、`comparison/` | 各方案计容与目标误差 < 1%；容积率、密度、绿地、限高、车位闭合；合规 12 项完成；形成加权排名 |
| 5 图纸与效果图 | `arch.py draw` | 每案 15 张图纸 + 5 张效果图 | PNG 均存在且 > 5KB；总平/平面/立面/剖面/鸟瞰/效果图齐全 |
| 6 演示视频 | `arch.py film` | 每案 `film/design_film.mp4` | 时长 25~60s，1920×1080，可播放；无 ffmpeg 时降级 GIF + HTML |
| 7 汇报与展示 | `arch.py present` + `arch.py canvas` | PPTX、HTML、无限画布 | PPTX 基础校验通过；HTML 可离线打开；画布页面自检通过 |
| 8 交付检查 | `arch.py check` | 终端清单 | 全部项为 ✓；否则按提示补跑对应命令 |

## 一键运行

```bash
python scripts/arch.py run <项目目录> --brief <任务书路径> --name "项目名称" --directions 3 --rounds 3 --workers 3
```

可选参数：`--skip-draw`（只出数据与文档，不渲染图片）、`--skip-film`（跳过视频）。分步运行更利于检查与迭代，尤其首次使用建议按阶段逐条执行。

## 设计过程中的沟通原则

1. **先确认再动手**：任务书缺用地面积、计容上限、限高、退线、功能面积、停车配比等刚性条件时，先列出待确认问题，不臆造规范数值。
2. **数据同源**：所有图纸、效果图、视频、汇报都读取 `direction.json` 的体量与指标；不要在绘图脚本里另写一套面积。
3. **概念阶段边界**：成果用于方案汇报与方向决策，不替代报规图、消防专项审查、日照分析、交通评估与施工图设计；所有页面保留免责声明。
4. **可追溯**：策略与汇报引用知识库条目编号（如 REG-001、TYP-003），便于修改知识后重跑并对比差异。
5. **动态迭代**：修改任务书、知识库或方向种子后，从对应阶段重跑即可；`state.json` 记录每阶段产物与时间。
