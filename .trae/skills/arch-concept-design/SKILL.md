---
name: "arch-concept-design"
description: "Architectural concept design end to end: brief parsing, editable knowledge base, strategy workshop, 2-3 schemes with drawings, renderings, film, PPTX/HTML and infinite canvas. Use for 建筑概念方案设计、比选与汇报。"
---

# 建筑概念方案设计（Arch Concept Design）

这是一套覆盖“任务书解读 → 知识库调用 → 策略推导 → 模拟主创讨论 → 2~3 个方案生成 → 汇报交付 → 无限画布展示”的完整工作流技能。所有脚本均在技能目录内，不依赖联网；你负责专业判断、需求澄清和成果审阅，脚本负责稳定生成图纸、效果图、视频、汇报文件与画布页面。

## 何时使用

- 用户要求做建筑概念方案、方案设计、拿地策划、方案比选、方案汇报 PPT；
- 用户提供设计任务书、场地条件、指标要求或红线资料，希望形成 2~3 个设计方向并出图；
- 用户要求维护建筑设计知识库、补充规范/案例/材料，并用知识库指导方案；
- 用户要求用无限画布展示设计过程、讨论记录与多方案成果。

## 核心原则

1. **先读任务书，再动笔**：先把用地、指标、功能、限高、退线、停车、场地条件拆清楚；缺关键信息先问用户，不猜测后假装确定。
2. **知识库是设计依据**：策略、规范校核、材料与案例必须引用知识库条目编号（如 `REG-004`），不凭空编造条文。
3. **先总图后单体，先剖面后立面**：策略与方案推导遵守“场地—体量—功能—空间—立面—景观”的顺序。
4. **三案必须真正不同**：围合院落式 / 板式退台式 / 街巷聚落式在体量原型、空间体验、立面气质、运营方式上形成清晰差异，而不是同一方案换颜色。
5. **数据与图纸同源**：总平、平面、立面、剖面、鸟瞰、面积指标全部由同一份 `direction.json` 的体量数据生成，不得手工编造与数据矛盾的图。
6. **专业边界要说清**：自动生成的是“概念方案深度”的图纸、效果示意与估算指标，可用于汇报与方向决策；正式报规、施工图须由具备资质的设计单位复核深化。
7. **说人话**：面向低代码用户，少用生僻术语；必须用专业词时顺带一句解释。

## 环境要求

- Python 3.10+，已安装 Pillow（视频帧合成、拼版、缩略图需要）。
- Chrome 或 Edge 浏览器（把 SVG 图纸渲染成高清 PNG；脚本会自动查找，也可用环境变量 `ARCH_BROWSER` 指定）。
- ffmpeg 可选（生成 MP4 需要；脚本会自动查找 PATH、Krita、D5 Render 等常见位置，也可用 `ARCH_FFMPEG` 指定；找不到时自动改成交互式 Gif/HTML 演示，不报错）。
- 不需要安装 `python-pptx`：PPTX 由内置原生写入器生成。

自检命令：

```bash
python .trae/skills/arch-concept-design/scripts/arch.py doctor
```

## 快速开始

在项目工作区根目录执行（后文 `<项目目录>` 指成果输出文件夹，`<任务书>` 支持 `.md/.txt/.docx/.json`）：

```bash
# 一键全流程（解析 → 知识库 → 策略 → 讨论 → 三案出图 → 视频 → 汇报 → 画布 → 自检）
python .trae/skills/arch-concept-design/scripts/arch.py run <项目目录> --brief <任务书路径> --name "项目名称" --directions 3 --rounds 3

# 分步执行（推荐先看解析与讨论，再决定是否继续）
python .trae/skills/arch-concept-design/scripts/arch.py parse <项目目录> --brief <任务书路径> --name "项目名称"
python .trae/skills/arch-concept-design/scripts/arch.py strategy <项目目录>
python .trae/skills/arch-concept-design/scripts/arch.py workshop <项目目录> --directions 3 --rounds 3
python .trae/skills/arch-concept-design/scripts/arch.py design <项目目录>
python .trae/skills/arch-concept-design/scripts/arch.py draw <项目目录> --workers 4
python .trae/skills/arch-concept-design/scripts/arch.py film <项目目录>
python .trae/skills/arch-concept-design/scripts/arch.py present <项目目录>
python .trae/skills/arch-concept-design/scripts/arch.py canvas <项目目录>
python .trae/skills/arch-concept-design/scripts/arch.py check <项目目录>
```

`<项目目录>` 为空时会自动创建；任务书请放在 `<项目目录>/brief.md`（或通过 `--brief` 指定）。`brief.doc` 等旧格式请先另存为 `.docx` 或 `.txt`。

## 标准工作流（必须按顺序推进）

### 阶段 0：接单与资料核对

- 读取用户提供的任务书、场地条件、红线图说明、指标表、功能清单、参考案例。
- 确认输出目录、方案数量（默认 3 个，允许 2~3 个）、讨论轮数（默认 3 轮）。
- 如果用户没给任务书：先用 [任务书模板](templates/brief_template.md) 向用户收集关键信息，不要在关键信息缺失时直接生成整套方案。
- 明确告诉用户：自动图纸为概念方案深度，指标为方案估算值，正式报批需按现行规范与地方规定复核。

### 阶段 1：解析任务书（`parse`）

执行 `parse`，读取并核对：

- `analysis/brief_analysis.json` 与 `analysis/brief_analysis.md`
- `analysis/open_questions.md`

必须做到：

1. 用通俗语言向用户复述：项目是什么、用地多大、能建多少、限高多少、有哪些功能、场地有什么特点、目前还有哪些没确认。
2. 检查 `assumptions`（暂定值）与 `open_questions`（待确认问题）。涉及用地面积、计容面积/容积率、限高、功能面积、退线、场地出入口等关键条件时，先用 `AskUserQuestion` 向用户确认；用户明确授权“先按经验假设推进”时才继续。
3. 核对指标逻辑：`计容面积 = 用地面积 × 容积率`；若任务书同时给出相互矛盾的数字，指出冲突并按更严格上限控制。
4. 如果解析漏项（例如特殊退线、限高、文保、地铁保护、日照要求），直接补充到 `brief_analysis.json` 的 `site_notes` / `goals` / `open_questions`，再继续。

### 阶段 2：知识库检索与补充

```bash
# 查看统计
python .trae/skills/arch-concept-design/scripts/arch.py kb stats
# 检索（支持中文关键词、类别、项目类型过滤）
python .trae/skills/arch-concept-design/scripts/arch.py kb search "滨水 院落 文化" --limit 10
```

- 自动检索结果保存在 `strategy/selected_knowledge.json`；策略、方案、汇报中引用编号。
- 用户临时提供的规范条文、案例、材料经验，用 `kb add` 写入知识库：

```bash
python .trae/skills/arch-concept-design/scripts/arch.py kb add --category principle --title "标题" --summary "一句话摘要" --content "要点1" --content "要点2" --tags "院落,滨水" --project-types "文化,办公"
python .trae/skills/arch-concept-design/scripts/arch.py kb update KB编号 --summary "新摘要" --content "新要点"
python .trae/skills/arch-concept-design/scripts/arch.py kb delete KB编号 --yes
```

- 只能引用知识库真实存在的条目；涉及具体规范强条时标注“需按现行版本及地方规定复核”。

### 阶段 3：设计策略（`strategy`）

执行 `strategy`，读取 `strategy/strategy.md`，并检查：

- `vision` 是否结合项目名称、类型、场地特点与任务书目标；
- `core_tensions` 是否抓住了主要矛盾（指标、开放性与运营、形象与造价、滨水与防洪、消防与景观等）；
- 六大策略是否覆盖：城市界面与场地、功能与流线、空间与形态、交通与地下、生态与景观、立面与材料；
- 每条策略是否有“问题 → 依据 → 动作 → 结果 → 指标影响 → 知识库引用”。

**专业增值**：脚本给出的是结构化基线。你应结合项目具体情况修改 `strategy/strategy.json` 的措辞与判断，再进入下一阶段；不得改变字段结构。

### 阶段 4：模拟主创讨论与确定方向（`workshop`）

执行 `workshop`，读取 `workshop/discussion.md` 与 `workshop/workshop.json`：

- 默认 3 轮：`破题发散 → 质询碰撞 → 收敛定调`；默认角色：主创建筑师、城市设计与总图、空间与功能、形态与立面、景观与生态、结构与成本、运营与策划。
- 检查是否真的形成了 2~3 个差异清晰、可行的方向（默认 A/B/C）：
  - A 围合院落式：内聚、院落、地域气质、公共客厅；
  - B 板式退台式：开放、通透、水平线条、效率与景观视野；
  - C 街巷聚落式：小尺度、街巷、灵活运营、工业/市井记忆。
- 与用户沟通时，只讲清“三案分别是什么、适合什么、取舍是什么”，不要一次性倾倒全部讨论文本。
- 如用户有偏好（例如只要 2 个方向、强化某类气质），修改 `workshop/workshop.json` 的 `directions` 或运行参数后重新执行 `design`。

### 阶段 5：方案生成与出图（`design` → `draw` → `film`）

1. `design`：把方向转成真实体量，计算面积、覆盖率、绿地率、高度、停车，生成 `compliance.json` 与 `comparison/`。若出现 `fail`，先修正（调整方向或指标），不要带病出图。
2. `draw`：为每个方向生成 SVG + 高清 PNG：
   - `01_site_plan` 总平面图
   - `02_plan_B1`、`03_plan_1F`…… `plan_roof` 各层平面图（地下、首层、各标准层/上部楼层、屋顶）
   - `elevation_south/north/east/west` 四个方向立面图 + `elevations_all` 拼版
   - `section_1-1`、`section_2-2` 剖面图 + `sections_all` 拼版
   - `birdseye_se`、`birdseye_sw` 两个场地鸟瞰图
   - `rendering_01_entrance`、`rendering_02_courtyard`、`rendering_03_terrace` 三张关键空间效果图
   - `concept_diagram` 概念生成与功能/景观结构图
   - `plans_key` 平面拼版、`manifest.json` 清单
3. `film`：每个方向生成 `film/design_film.mp4`（无 ffmpeg 时为 `design_film.gif` + `film.html`），含片头、总平、鸟瞰、平面、立面剖面、效果图、设计要点与片尾。
4. **必须抽查**：用图片查看工具打开每个方向的总平、鸟瞰、至少一张平面和一张效果图，检查是否有文字重叠、空白、缺图、朝向错误、明显不协调；发现问题记录到 `debug_log.md` 并修正。
5. `check`：确保 `required outputs` 全部存在、尺寸>0、指标合规或已明确标注风险。

### 阶段 6：标准化汇报文件（`present`）

执行 `present`，生成：

- `presentation/final_report.pptx`：16:9 可编辑 PPT，含封面、目录、任务书解读、场地条件、策略、知识库依据、主创讨论、三案总览、每案 7 页（概念/总平/平面/立面剖面/鸟瞰/效果）、比选、推荐与下一步、封底。
- `presentation/final_report.html`：离线可打开的完整汇报网页，支持大图查看、嵌入视频、打印。

检查：PPTX 文件大于 1MB 且可被 Python 解析结构；HTML 中引用的图片与视频路径都存在。向用户提供这两个文件的链接。

### 阶段 7：无限画布（`canvas`）

执行 `canvas`，生成 `canvas/index.html`（数据已内嵌，双击即可离线打开）：

- 阶段泳道：任务书解读 → 知识库 → 策略 → 主创讨论 → 三案并排 → 比选与交付。
- 操作：拖动画布平移、滚轮缩放、拖拽卡片、添加便签并编辑、画笔标注、连线、卡片批注、搜索筛选、方案/阶段快速定位、小地图、保存布局到本地、导出布局 JSON、点击图片看大图、播放方案视频。
- 把 `canvas/index.html` 作为主入口链接交给用户，并说明“双击就能打开，不需要装软件”。

### 阶段 8：闭环检查与复盘

- 执行 `check <项目目录>`，确认所有交付物齐全。
- 用通俗语言给出总结：三案各是什么、推荐哪个及原因、指标是否满足、还有哪些待确认事项、下一步需要做什么。
- 用户确认后，可把本项目沉淀的经验用 `kb add --category lesson` 写回知识库（需用户同意或明确要求）。

## 命令速查

| 命令 | 作用 | 主要输出 |
|---|---|---|
| `doctor` | 检查 Python、Pillow、浏览器、ffmpeg | 环境报告 |
| `parse <dir> --brief <file> [--name]` | 解析任务书，算指标，列问题 | `analysis/` |
| `strategy <dir>` | 生成策略框架并检索知识库 | `strategy/` |
| `workshop <dir> [--rounds N] [--directions 2|3]` | 模拟多轮主创讨论，产出方向 | `workshop/` |
| `design <dir>` | 参数化体量、面积/规范校核、方案比选 | `directions/*/direction.json`、`comparison/` |
| `draw <dir> [--workers 4] [--direction A]` | 生成图纸、效果图、概念图与拼版 | `directions/*/*.png/svg` |
| `film <dir> [--direction A]` | 生成方案演示视频（MP4/GIF/HTML） | `directions/*/film/` |
| `present <dir>` | 生成标准汇报 PPTX 与 HTML | `presentation/` |
| `canvas <dir>` | 生成无限画布页面与缩略图 | `canvas/` |
| `check <dir>` | 完整性、合规与交付自检 | 终端报告 + `check_report.json` |
| `run <dir> --brief <file>` | 一键全流程 | 全部 |
| `kb list|search|show|add|update|delete|export|stats` | 知识库增删改查 | `knowledge/` |

## 关键数据契约（供你审阅与手工微调）

- `analysis/brief_analysis.json`：`meta`、`site`、`indicators`、`program`、`goals`、`site_notes`、`assumptions`、`open_questions`、`sources`、`derived`。
- `strategy/strategy.json`：`vision`、`positioning`、`core_tensions`、`spatial_framework`、`pillars`、`design_rules`、`target_matrix`、`kb_refs`。
- `workshop/workshop.json`：`rounds[]`（`role`、`speaker`、`text`、`topic`）、`decisions[]`、`directions[]`（`id`、`name`、`subtitle`、`archetype`、`concept`、`story[]`、`spatial_moves[]`、`facade`、`landscape`、`pros[]`、`cons[]`、`risks[]`、`scores`）。
- `directions/<A|B|C>/direction.json`：在方向基础上追加 `blocks[]`（米制坐标、层数、功能角色）、`stats`（面积、覆盖率、绿地率、高度、停车等）、`massing`。
- 修改 `direction.json` 中 `blocks` 后重新执行 `draw`/`film`/`present`/`canvas`，图纸与汇报会自动同步。

## 知识库说明

- 数据文件：`knowledge/kb.json`，共 8 类：`regulation` 规范标准、`principle` 设计原理、`typology` 类型策略、`case` 案例参考、`material` 材料构造、`climate` 气候地域、`presentation` 表达汇报、`lesson` 经验复盘。
- 支持 `status`：`verified`（已核对要点）、`reference`（参考）、`draft`（草稿）。涉及具体强条数值时保持谨慎，标注以现行版本为准。
- 知识库内容作为策略与合规说明的核心依据；每次运行把命中的条目写入 `strategy/selected_knowledge.json` 并在汇报中展示来源编号。
- 详述见 [知识库维护说明](references/03-knowledge-base.md)。

## 重要提醒与质量红线

- **不要伪造规范条文号、精确面积或审批结论**；不确定时写“需专项复核”。
- **不要跳过用户确认**：关键指标缺失或相互矛盾时先提问，再推进。
- **不要跳过图像抽查**：脚本退出码为 0 不代表图面好看、文字没重叠。
- **方案差异必须真实存在**：建筑布局、空间体验、立面材料、景观策略、适用场景至少四项不同。
- **交付链接用 `computer://`**：最终向用户给出 `canvas/index.html`、`presentation/report.html`、`presentation/design_report.pptx` 与各方案视频的可点击链接。
- 每次调试或修复代码，把问题、定位、修复与验证写入技能根目录的 `debug_log.md`；项目运行错误也会自动追加到 `<项目目录>/debug_log.md`。

## 参考文件

- [工作流与阶段检查表](references/01-workflow.md)
- [任务书解析指南](references/02-brief-parsing.md)
- [知识库维护](references/03-knowledge-base.md)
- [策略与主创讨论方法](references/04-strategy-and-workshop.md)
- [制图与视觉标准](references/05-drawing-standards.md)
- [规范校核要点（概念阶段）](references/06-cn-codes-checklist.md)
- [汇报与交付标准](references/07-deliverables.md)
- [无限画布操作说明](references/08-infinite-canvas.md)
- [任务书模板](templates/brief_template.md)
- [包维护说明](README.md)
