# 建筑概念方案设计技能（arch-concept-design）

一套“从任务书到汇报文件”的完整设计助手。把设计任务书交给它，它会先读懂条件、查知识库、写设计策略，再模拟一场主创讨论，推出 2~3 个真正不同的方案，并自动画出图纸、鸟瞰与效果图，合成演示视频、汇报 PPT、网页和一块可以拖来拖去的无限画布。

## 它能做什么

| 能力 | 说明 |
| --- | --- |
| 任务书解析 | 读取 md / txt / json / docx（pdf 可选），提取用地、计容、容积率、密度、绿地率、限高、层数、退线、停车、功能面积与场地条件；缺失关键项会列出来提醒确认 |
| 动态知识库 | 内置 46 条起步知识（规范、原理、类型、案例、材料、气候、表达、复盘），支持随时新增、修改、删除、搜索、导出；策略与汇报会标明引用了哪几条 |
| 设计策略 | 自动生成项目愿景、4 个核心矛盾、6 大策略支柱、空间结构、设计规则和目标矩阵 |
| 模拟主创讨论 | 7 个专业角色、3 轮讨论（发散 → 质询 → 收敛），最后形成 3 个差异化方向与评分 |
| 多方案生成 | 每个方案自动排布体量、分配功能面积、核算指标，并逐项检查 12 条合规要点，自动比选排名 |
| 图纸与效果图 | 每案 15~17 张 A3 图纸（总平、地库、各层、屋顶、四向立面、两个剖面）+ 5 张效果图（2 鸟瞰 + 3 人视） |
| 设计演示视频 | 每案一支约 45 秒的 1080P 演示视频，带转场、字幕与指标卡 |
| 标准化汇报 | 41 页 16:9 汇报 PPTX + 可离线打开、可打印成 PDF 的网页成果页 |
| 无限画布 | 7 条泳道、50 多张卡片，可自由平移缩放、拖拽排布、贴便签、写文字、画线、连线，自动保存布局 |

## 安装

把整个 `arch-concept-design` 文件夹放到下面任一位置即可（已经在本工作区的 `.trae/skills/` 中）：

- 当前项目：`<项目根>/.trae/skills/arch-concept-design/`
- 个人全局：`C:\Users\<用户名>\.trae-cn\skills\arch-concept-design\`

不需要联网安装任何东西。环境要求：

- Python 3.10 及以上（本机 3.13），已装 Pillow
- Chrome 或 Edge（把图纸转成图片、页面自检用；可用环境变量 `ARCH_BROWSER` 手动指定）
- ffmpeg 可选（合成 MP4；找不到会自动改成交互式 GIF/HTML 演示，不报错）

检查环境：

```powershell
python .trae\skills\arch-concept-design\scripts\arch.py doctor
```

## 快速开始

### 一键全流程

```powershell
python .trae\skills\arch-concept-design\scripts\arch.py run projects\riverfront-creative-center `
  --brief .trae\skills\arch-concept-design\examples\riverfront-creative-center\brief.md `
  --name "滨江创意文化中心" --directions 3 --rounds 3 --workers 3
```

### 分步执行

```powershell
arch.py doctor                                  # 0 环境检查
arch.py init <项目目录>                         # 建立项目文件夹
arch.py parse <项目目录> --brief <任务书> --name "项目名"   # 1 读懂任务书
arch.py strategy <项目目录>                     # 2 设计策略
arch.py workshop <项目目录> --directions 3 --rounds 3     # 3 主创讨论
arch.py design <项目目录>                       # 4 体量、指标、合规与比选
arch.py draw <项目目录>                         # 5 图纸与效果图（可加 --directions A --kinds sheets）
arch.py film <项目目录>                         # 6 演示视频（可加 --directions A）
arch.py present <项目目录>                      # 7 PPTX 与 HTML 成果页
arch.py canvas <项目目录> --selftest            # 8 无限画布并自检
arch.py check <项目目录>                        # 9 交付完整性检查
```

> Windows 下 `arch.py` 前要加 `python`，路径建议使用完整脚本路径（如上）。目录名不要含空格；项目名可以中文。

### 知识库管理

```powershell
arch.py kb stats
arch.py kb list --category regulation --limit 50
arch.py kb search "滨水 院落 文化" --project-type 文化创意 --limit 10
arch.py kb show REG-001
arch.py kb add --category lesson --title "滨水项目复盘" --summary "一句话经验" `
  --content "第一条要点" --content "第二条要点" --tags "滨水,复盘" --project-types "文化创意"
arch.py kb update LES-005 --status verified
arch.py kb delete LES-005 --yes
arch.py kb export --out knowledge/kb.md
```

条目编号自动生成（规范 REG、原理 PRI、类型 TYP、案例 CAS、材料 MAT、气候 CLI、表达 PRE、复盘 LES）。修改知识后重跑策略及后续步骤即可同步更新引用。

## 输出目录（以示例项目为例）

```
projects/riverfront-creative-center/
  brief.md                      任务书副本
  analysis/                     解析结果、待确认问题、场地分析图
  strategy/                     策略、引用知识、策略框架图
  workshop/                     三轮讨论记录与方向种子
  directions/A|B|C/             每案的数据、合规、说明、图纸、效果图、视频
  comparison/                   比选图与讲解
  presentation/                 design_report.pptx、report.html、assets/
  canvas/                       无限画布 index.html、data.js、thumbs/
  state.json                    各阶段完成状态
```

## 文档与模板

- 主流程说明：[SKILL.md](SKILL.md)
- 详细参考文档：`references/01-workflow.md` ~ `08-infinite-canvas.md`
- 空白任务书模板：`templates/brief_template.md`
- 示例任务书：`examples/riverfront-creative-center/brief.md`
- 知识库文件：`knowledge/kb.json`

## 如何扩展

- **增加设计方向**：在 `scripts/direction_seeds.py` 加叙事种子，在 `scripts/massing.py` 加对应体量配方（包络坐标、层数、屋顶、功能分配），再在 `scripts/palettes.py` 加一套色板。
- **增加知识**：直接用 `arch.py kb add`，无需改代码。
- **调整图纸/效果图风格**：改 `scripts/draw_*.py` 或 `palettes.py`；所有画面由同一份方案数据驱动，改一处同步生效。
- **改汇报版式**：PPT 在 `scripts/pres_ppt_*.py`，网页在 `scripts/pres_html.py` + `templates/report_template.html`，画布在 `templates/canvas_template.html` + `scripts/canvas.py`。
- **代码结构**：每个小模块只做一件事，例如解析、体量、合规、图纸、效果图、视频、PPT、HTML、画布各一个文件，方便单项替换。

## 重要限制与边界

- 自动校核只用于概念方案阶段的方向判断，**不能替代报规、消防、日照、交通、人防、节能、施工图等正式审查**；报建前必须由有资质的设计单位按现行规范复核。
- 示例任务书与所有知识条目的数值为演示与起步参考，具体项目请核对当地现行规定，并在知识库中更新。
- 无网络环境也能完整运行；无需安装 python-pptx 等额外包。
- 自动生成的汇报 PPT 建议在本机 PowerPoint / WPS 中打开抽查一次字体换行（中文字体为 Microsoft YaHei）。
- 生成结果均为程序化矢量插画与概念图纸，不是照片级写实渲染；可在深化阶段用专业软件二次表现。

## 常见问题

| 问题 | 处理 |
| --- | --- |
| 提示找不到 Python 包 | 先运行 `arch.py doctor` 看缺什么；必须只有 Pillow，ffmpeg 可选 |
| 图片没出来或空白 | 确认 Chrome/Edge 可用；设置 `set ARCH_BROWSER=C:\...\chrome.exe` 再试 |
| 视频没生成 MP4 | 装上 ffmpeg 或设置 `ARCH_FFMPEG`；没有时会生成 GIF + HTML 演示 |
| 图纸想单独重画 | `arch.py draw <项目> --directions A --kinds sheets`（可选 sheets / axo / perspectives） |
| 改完知识库没生效 | 从 `strategy` 开始往后重跑，或直接重跑 `run` |
| 画布布局乱了 | 打开画布点“重置”；或删除浏览器本地存储中对应项目的数据 |

更详细的问题记录与修复过程见技能根目录及工作区根目录的 `debug_log.md`。
