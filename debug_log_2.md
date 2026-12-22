# 调试日志（二）

承接 `debug_log.md` 第 88 节；原日志接近千行，从本节起顺序续记，编号不重置。

## 各模块问题与修复

### 89. 技能节点手动单步运行（v0.55.0，M4 第五小步）
- 时间：2026-12-22 08:46
- 模块：`studio/board_skill.py`、`studio/board.py`、`studio/server.py`、`studio/selftest.py`、`studio/selftest_cases_lineage.py`、`studio/web/{board.js,board_assets.js,board_bind.js,board_card.js,core.js,i18n_dict_ask.js,index.html}`、`studio/__init__.py`、`README.md`
- 变更：
  1. **真实技能节点**：新增 `board_skill.run_skill()`，只接受真实存在且可用的技能引用节点；新增 `POST /api/projects/{pid}/board/cards/{cid}/skill-run`，直接调用既有 `tasks.start_step(project_id, step_id, {})`，任务仅含选中的一个技能。
  2. **持久化运行元数据**：技能节点初始为 `ready / run_count=0`；每次成功启动后记录 `run_count / last_task_id / last_run_at / updated_at`，启动失败不增加计数。
  3. **复用原执行链路**：继续由原技能引擎、任务日志、画布要求、步骤运行对账和确认门负责执行与结果；等待确认或已有活动任务时沿用原任务系统拒绝重复启动，不新增画布专用执行引擎。
  4. **画布状态与确认入口**：卡片根据现有 `S.task` 和 `S.boardFlow.nodes` 推导执行中、等待确认和已确认状态，不复制第二套状态；显示运行次数、重新运行和「去确认当前步骤」，启动后使用现有轮询刷新任务与画布。
  5. **中英界面**：资产操作改为「添加技能节点」，补齐运行、等待、错误、提示与成功反馈的中英词条；保留「选中并提问」为次级操作，版本升级到 v0.55.0。
  6. **自检**：新增 `part_board_skill()` 10 项，覆盖独立项目、真实节点、非法技能与卡类型拒绝、单步任务、确认门、重复启动拦截、元数据与步骤对账、确认完成和下游不自动执行。
- 问题与处理：
  1. 首次全量自检出现多项既有模型 / 网络断言失败和 `WinError 10048`，新技能节点检查仍通过；沙箱外复跑仍失败，排除单纯沙箱限制。
  2. 系统动态 TCP 范围为 16384 个端口，腾讯 Androws `EngineManager.exe`（PID 38492）持有 15629 个 `CloseWait` 连接，造成端口资源耗尽。经用户明确授权后结束该进程，`Bound` 降至 2575、`CloseWait` 降至 2457，全量自检随后通过；命令的非零提示仅来自后续查询已不存在的 PID。
  3. 内置浏览器桥连续返回 `Browser operation belongs to an inactive execution round.`，未能完成页面操作；改用本机 Python Playwright 驱动已安装 Chrome。首次脚本被展开的画布工具栏遮挡语言按钮，收起工具栏后复验通过，未为测试脚本问题修改业务代码。
- 验证：
  1. 相关 Python `py_compile`、JavaScript `node --check` 均通过；`python -X utf8 -m studio.selftest` → **282/282 通过，失败 0 项**。输出开头的 `EOF marker not found` 未导致断言失败，命令退出码为 0。
  2. Chrome 中文实测：添加 `parse` 技能节点后不自动运行；点击后仅启动 `["parse"]`，显示「已运行 1 次 / 等待您确认」，可从节点进入工作台确认；确认后任务 `done`，节点显示「重新运行」。
  3. Chrome 英文复验：初始、等待和完成状态分别显示 `Skill node / Run this skill`、`Ran 1 times / Awaiting your confirmation / Confirm current step`、`Run again / Confirmed`，手动单步说明完整；浏览器无页面异常或控制台错误。
  4. 返回画布后 `parse=confirmed`、`strategy=not_started`，证明未自动执行下游；临时项目 `chrome-skill-node`、验收脚本、截图目录和本机服务均已清理。
- 备注：本轮只做用户显式点击的单技能、单步运行；不支持批量执行，不自动运行下游，不新增模型调用，不声明 M4 完成。重复运行沿用 `tasks.start_step()` 的既有重跑语义，本轮没有新增成果防覆盖机制。

### 90. 成果节点挂上画布（v0.56.0，M4 第六小步）
- 时间：2026-12-22 08:55
- 模块：`studio/board_output.py`、`studio/server.py`、`studio/selftest.py`、`studio/selftest_cases_lineage.py`、`studio/web/{board.js,board_assets.js,board_card.js,i18n_dict_ask.js,index.html}`、`studio/__init__.py`、`README.md`
- 变更：
  1. **只读成果节点**：新增 `board_output.list_outputs()` 复用 `projects.deliverables()` 列出已有成果，`add_output_card()` 生成 `type=reference / ref_kind=output` 的只读卡片，只存标题、类型、打开地址，不复制文件内容。
  2. **一份成果一个节点**：同一 `ref_id` 已存在时直接返回原卡片并带 `existed=True`，前端提示「这个成果已在画布上」，避免重复卡片堆叠。
  3. **接口**：新增 `GET /api/projects/{pid}/board/outputs`（列出）与 `POST`（按 `key` 挂节点，可带坐标）。
  4. **资产面板第五类**：`board_assets.js` 增加「成果」标签与「添加成果节点」按钮，沿用既有点击与拖放逻辑；`board.js` 在打开面板时按当前项目加载成果，成果走独立接口而不是通用引用接口。
  5. **画布卡片**：成果卡显示「成果节点 / 只读成果」，主操作为「打开成果」新标签打开原始文件，不显示运行按钮，也不参与「选中并提问」的参考注入；补齐中英词条，版本升级到 v0.56.0。
  6. **自检**：新增 `part_board_output()` 6 项，覆盖独立项目、成果列出与只读标记、节点字段、重复添加复用、非法成果拒绝、成果不能当技能运行。
- 问题与处理：
  1. 首次 Chrome 脚本在英文状态下用中文标题定位卡片超时，原因是标题会随界面语言翻译；改为先取卡片 `data-bd-card` 标识再定位，未改动业务代码。
  2. 第二次运行出现一次 `net::ERR_NO_BUFFER_SPACE` 资源加载报错，属于本机瞬时网络缓冲问题；增加失败请求采集后复跑，失败请求为空，控制台无错误。
- 验证：
  1. 相关 Python `py_compile` 与 4 个 JavaScript `node --check` 通过；`python -X utf8 -m studio.selftest` → **288/288 通过，失败 0 项**（较上轮 +6）。
  2. Chrome 中文实测：成果标签可列出项目成果，「添加成果节点」生成只读节点，「打开成果」链接指向 `/files/.../strategy/strategy.md`；再次添加提示已在画布上，画布仍只有 1 个成果节点。
  3. Chrome 英文复验：显示 `Output node / Read-only output / Open output` 与完整只读说明，切回中文后节点完整，控制台无错误。
  4. 临时项目 `chrome-output-node`、验收脚本、截图目录均已清理；`projects/` 无自检残留。
- 备注：本轮成果节点只读，不提供画布内编辑、版本回看或导出；文字成果的编辑与历史仍走工作台，M4 尚未完成。

### 91. 成果编辑与历史入口（v0.57.0，M4 第七小步）
- 时间：2026-12-22 09:00
- 模块：`studio/board_output.py`、`studio/selftest_cases_lineage.py`、`studio/web/{board.js,board_bind.js,board_card.js,core.js,nav.js,workbench.js,i18n_dict_ask.js,index.html}`、`studio/__init__.py`、`README.md`
- 变更：
  1. **入口接工作台**：文字成果节点新增「去工作台编辑」，点击后写入 `S.wbPendingOverride` 并跳转工作台；`renderWorkbench()` 渲染完成后自动调用既有 `openOverrideEditor()`，复用原来的覆盖编辑器、历史回看与恢复逻辑，不新建第二套编辑界面。
  2. **成果摘要补字段**：`board_output.list_outputs()` 增加 `history_count`，并在摘要中区分「已确认（用户）」与只读文案；历史读取失败按 0 处理，不影响列成果。
  3. **状态实时回显**：新增 `loadBoardOutputs()` 在进入画布时加载成果实时状态；成果卡以实时数据为准显示「已确认（用户）」「有历史版本」，打开地址在用户覆盖后自动指向覆盖文件，卡片自身不维护第二套状态。
  4. **只读边界不变**：节点仍不改写项目文件；不可编辑成果（网页、汇报文件、图片）只保留「打开成果」，`editable` 在卡片上留存作为入口依据。
  5. **中英界面**：新增「去工作台编辑」「有历史版本」、编辑说明与跳转提示的中英词条，版本升级到 v0.57.0。
  6. **自检**：`part_board_output()` 增加 3 项，覆盖文字成果可编辑且初始无历史、节点带编辑入口标记、连续覆盖后标记用户版本并累计 1 个历史版本。
- 问题与处理：
  1. Chrome 脚本第一次运行在删除不存在项目时收到 400 而非 404，脚本按两者都视为「无需删除」处理。
  2. 第二次运行切英文时页面仍停在工作台，画布节点未渲染导致等待超时；脚本先切回画布再切语言，复跑通过，业务代码未因此改动。
- 验证：
  1. `py_compile` 与 7 个 JavaScript `node --check` 通过；`python -X utf8 -m studio.selftest` → **291/291 通过，失败 0 项**（较上轮 +3）。
  2. Chrome 中文实测：节点显示「去工作台编辑」及说明；点击后跳到工作台并自动打开该成果编辑器且正文为当前原文；保存后成果转为用户版本，打开地址指向 `studio/overrides/strategy_md.md`；返回画布节点显示「已确认（用户）」。
  3. 第二次保存后节点显示「有历史版本」，编辑器历史区出现 1 个可载入入口；英文界面显示 `Edit in workbench / Confirmed (user) / History available / Open output` 与完整说明，控制台无错误。
  4. 临时项目 `chrome-output-edit`、验收脚本与截图目录均已清理。
- 备注：本轮只提供编辑与历史入口，不提供画布内直接编辑、版本并排对比或批量恢复；M4 尚未完成。

### 92. 成果导出与历史清单（v0.58.0，M4 第八小步）
- 时间：2026-12-22 09:05
- 模块：`studio/board_output.py`、`studio/server.py`、`studio/selftest_cases_lineage.py`、`studio/web/{board_card.js,board_bind.js,core.js,i18n_dict_ask.js,index.html}`、`studio/__init__.py`、`README.md`
- 变更：
  1. **单文件 HTML 导出**：`board_output.export_html()` 读取当前版本或指定历史版本，用 `md_to_html()` 转换标题、列表、引用、分隔线与行内标记，输出自带样式的完整 HTML 文档，不写任何项目文件。
  2. **接口**：新增 `GET /api/projects/{pid}/board/outputs/{key}/export?name=<历史版本>`，返回文件名、来源（用户版本 / AI 原文 / 历史版本）与 HTML 文本；仅文字成果可导出，其余返回「这个成果不支持导出」。
  3. **前端下载**：`board_bind.js` 取回 HTML 后用 Blob + 临时链接触发浏览器下载，文件名沿用后端返回；期间禁用按钮防重复点击。
  4. **历史清单**：成果卡更多菜单新增「导出 HTML」「历史清单」，历史展开区直接调用既有覆盖历史接口，条目链接到对应 `overrides_history` 文件，展开与收起不离开画布。
  5. **中英界面**：新增导出、历史清单、收起历史与导出提示词条，版本升级到 v0.58.0。
  6. **自检**：`part_board_output()` 增加 3 项，覆盖当前版本导出（文件名、来源、正文）、历史版本单独导出、不支持的成果拒绝导出。
- 问题与处理：
  1. 首次 Chrome 脚本切英文后用 `innerText` 判断导出按钮，因更多菜单处于收起状态而失败；改为按按钮可见性判断并按需展开更多菜单，复跑通过，业务代码未改。
- 验证：
  1. `py_compile` 与 4 个 JavaScript `node --check` 通过；`python -X utf8 -m studio.selftest` → **294/294 通过，失败 0 项**（较上轮 +3）。
  2. Chrome 中文实测：更多菜单导出下载 `strategy_md.html`，开头为 `<!doctype html>`，正文含当前用户版本「用户版本二 / 双首层」，标题与列表转换正确。
  3. 「历史清单」展开后出现指向 `/studio/overrides_history/strategy_md/*.md` 的条目，按钮变为「收起历史」，再次点击收起。
  4. Chrome 英文界面显示 `Export HTML`、`Version list`，导出文件名与内容一致，控制台无错误；临时项目 `chrome-output-export`、脚本与下载文件均已清理。
- 备注：本轮只有文字成果可导出 HTML，不含 PDF、批量导出或版本差异对比；M4 尚未完成。

### 93. 参考图解读挂上画布（v0.59.0，M4 第九小步）
- 时间：2026-12-22 09:55
- 模块：`studio/board_refcard.py`（新增）、`studio/refcards.py`、`studio/server.py`、`studio/selftest_cases_lineage.py`、`studio/selftest.py`、`studio/web/{board.js,board_assets.js,board_card.js,board_bind.js,core.js,i18n_dict_ask.js,index.html}`、`studio/__init__.py`、`README.md`
- 变更：
  1. **上传即建节点**：`board_refcard.analyze_and_attach()` 调用既有 `refcards.analyze_card()` 解读图片，取最新卡挂成 `ref_kind="refcard"` 的待确认节点，节点带图片地址、客观描述与四类要点；同一张卡只保留一个节点，重复挂载返回 `existed=True`。
  2. **无模型兜底**：`refcards.create_manual()` 抽出公共的 `_save_upload()` 后新增，未配置看图模型时只存图片并生成空白解读卡，接口返回 `fallback=True`，前端提示可手动填写，上传流程不中断。
  3. **确认才算依据**：新增 `confirm_refcard()` / `update_refcard()`，两者都会把解读卡最新内容同步回画布节点（标题、摘要、状态、四类要点），工作台与画布始终同源；确认后沿用既有 `refcards.context_line()` 自动进入 AI 上下文。
  4. **接口**：新增 `GET/POST /api/projects/{pid}/board/refcards`（清单、上传解读）与 `POST .../refcards/{rid}/{attach|update|confirm}`。
  5. **前端**：资产面板新增「参考图」标签与上传表单（类型、名称、补充说明），列表项带「挂到画布 / 已在画布」；`board_card.js` 新增 `refcardBody()` 渲染缩略图、描述与要点列表，`board_bind.js` 处理确认、编辑、保存、取消，编辑时就地改并写回同一张卡。
  6. **中英界面**：新增标签、上传表单、确认/编辑按钮、兜底与保存提示等词条及 `可借鉴：/不照搬：` 摘要模式，版本升级到 v0.59.0。
  7. **自检**：新增 `part_board_refcard()` 11 项，覆盖上传成节点、清单标记、重复挂载复用、编辑写回、确认同步、确认后进入 AI 上下文、无模型兜底、非法挂载拒绝、删节点保留解读卡。
- 问题与处理：
  1. `board.js` 改动资产面板加载时误替换了 `loadBoardOutputs()` 的函数头，语法检查前已发现并补回，业务逻辑未受影响。
  2. 浏览器验收无法自动选择本地文件，改为先用接口生成解读卡，再在页面验证「挂到画布、确认、就地编辑」与英文界面，覆盖同一套前端逻辑。
- 验证：
  1. `py_compile` 与 6 个 JavaScript `node --check` 通过；`python -X utf8 -m studio.selftest` → **305/305 通过，失败 0 项**（较上轮 +11）。
  2. Chrome 中文实测：待确认解读卡点「确认解读」后显示绿色「已确认（用户）」，编辑「客观描述」保存后卡片正文即时更新，控制台无错误。
  3. Chrome 英文实测：资产面板「Reference image」标签点「Add to canvas」新增卡片标题为「Reference reading」，主按钮「Confirm reading」，更多菜单含「Edit reading」，提示语完整，控制台无错误。
  4. 临时项目 `chrome-refcard-node` 与服务均已清理。
- 备注：本轮只做单张图片的上传解读与确认，不含多图批量解读、画布内裁切或让 AI 直接改动正式成果；M4 尚未完成。

### 94. 模板草案挂上画布（v0.60.0，M4 第十小步）
- 时间：2026-12-22 10:15
- 模块：`studio/board_tpldraft.py`（新增）、`studio/server.py`、`studio/selftest_cases_lineage.py`、`studio/selftest.py`、`studio/web/{board.js,board_assets.js,board_card.js,board_bind.js,core.js,i18n_dict_ask.js,index.html}`、`studio/__init__.py`、`README.md`
- 变更：
  1. **上传即拆解成节点**：`board_tpldraft.analyze_and_attach()` 复用 `templates.analyze_template()` 拆出版式草案，取最新一份挂成 `ref_kind="tpldraft"` 的待确认节点；节点带主图区、配色、版式规则与复用建议，同一份草案只保留一个节点。
  2. **确认进模板库**：`confirm_tpldraft()` 调用既有 `templates.confirm_draft()`，把节点同步为「模板草案（已确认）」；确认后草案离开待确认清单，模板出现在模板库，可继续用原流程生成待确认排版图。
  3. **放弃即清理**：`discard_tpldraft()` 同时移除草案与画布节点，已确认模板与其它节点不受影响；删除节点不会删除草案或模板。
  4. **接口**：新增 `GET/POST /api/projects/{pid}/board/tpldrafts`（清单、上传拆解）与 `POST .../tpldrafts/{tid}/{attach|confirm|discard}`。
  5. **前端**：资产面板新增「模板草案」标签与上传表单（草案名称可选），列表项显示「挂到画布 / 已在画布」；`board_card.js` 新增 `tpldraftBody()` 渲染配色色块与规则，`board_bind.js` 处理确认与放弃，确认/放弃后草案清单与模板库一起刷新。
  6. **中英界面**：新增标签、上传、确认/放弃、色块标题、提示与确认框词条，版本升级到 v0.60.0。
  7. **自检**：新增 `part_board_tpldraft()` 8 项，覆盖上传成节点、清单标记、重复挂载复用、确认进库并移出草案、放弃清理、非法挂载拒绝。
- 问题与处理：
  1. 浏览器复用旧标签页导致面板看不到新标签，判定为页面缓存而非代码问题；新开标签页后 7 个标签与草案卡片均正常显示。
  2. 浏览器自动化轮次用尽，确认按钮点击改由本地服务接口复验：节点转为 `模板草案（已确认）/ confirmed`，模板进入模板库，随后清理测试模板与临时项目。
- 验证：
  1. `py_compile` 与 6 个 JavaScript `node --check` 通过；`python -X utf8 -m studio.selftest` → **313/313 通过，失败 0 项**（较上轮 +8）。
  2. 本地服务复验：确认后节点标签与状态正确、模板进入库、草案清空，删除接口清理后模板库恢复原样。
  3. Chrome 英文界面实测：「Template draft」标签计数 1、草案行按钮为 disabled「On canvas」、卡片显示「Confirm template draft」，控制台无错误。
  4. 临时项目 `chrome-tpldraft-node`、测试草案与模板均已清理。
- 备注：画布内不做草案字段编辑（仍在模板页编辑），本轮不含批量拆解或多草案合并；M4 尚未完成。

### 95. 多图批量解读与模板批量拆解（v0.61.0，M4 第十一小步）
- 时间：2026-12-22 10:45
- 模块：`studio/board_refcard.py`、`studio/board_tpldraft.py`、`studio/server.py`、`studio/selftest_cases_lineage.py`、`studio/selftest.py`、`studio/web/{board.js,board_assets.js,core.js,i18n_dict_ask.js,index.html}`、`studio/__init__.py`、`README.md`
- 变更：
  1. **参考图批量解读**：`board_refcard.analyze_batch()` 逐张解读，最多 6 张，一次算好行首坐标后按 360 间距并排挂节点；未配置看图模型时单张退回空白解读卡，其它错误按文件名记入 `errors`，全失败才整体报错。
  2. **模板批量拆解**：`board_tpldraft.analyze_batch()` 逐张拆解，最多 4 张，同样并排挂节点；模板走严格模式，缺模型只记失败不建空白草案；批量时名称自动补序号。
  3. **接口兼容**：`POST /api/projects/{pid}/board/refcards` 与 `.../tpldrafts` 在请求体带 `images` 数组时走批量，否则维持原单张逻辑，返回 `batch/ok_count/fail_count/items/errors`。
  4. **前端**：两个上传表单改为多选并标注张数上限，上传期间显示「解读中…（x/y）」「版式拆解中…（x/y）」进度；批量结果分条提示成功张数、兜底张数与失败文件名；名称字段标注「单张」生效。
  5. **中英界面**：新增批量上传说明、进度、结果与超限提示，版本升级到 v0.61.0。
  6. **自检**：新增 `part_board_batch()` 6 项，覆盖多图并排成节点、单张失败保留成功项、超过上限拒绝、模板批量并排、模板部分失败。
- 问题与处理：
  1. 浏览器验收阶段客户端报「不支持子代理隔离」，浏览器工具整体不可用；本轮改用接口层逐项复验坐标与数量（2 张参考图卡片同一 Y、X 相差 360；2 份草案同一 Y 并排），前端只做 `node --check` 语法检查，页面实测留待下次。
- 验证：
  1. `py_compile` 与 5 个 JavaScript `node --check` 通过；`python -X utf8 -m studio.selftest` → **319/319 通过，失败 0 项**（较上轮 +6）。
  2. 本地服务复验：2 张图片批量返回 `batch=True / ok=2`，画布 4 张节点坐标符合并排布局；草案与临时项目清理后模板库恢复为空。
  3. 临时项目 `chrome-batch-node`、测试草案均已清理，服务已停止。
- 备注：批量上传未做并发（逐张串行，避免抢占模型额度），也不支持一次跨项目导入；M4 的批量项已补齐，是否收口待确认。

### 96. M4 收口（v0.62.0）
- 时间：2026-12-22 11:05
- 模块：`studio/__init__.py`、`studio/web/{index.html,i18n_dict_ask.js}`、`README.md`、`项目开发计划_v0.3.md`
- 变更：
  1. 版本升级到 v0.62.0，侧栏版本标注「M4 收口」，补英文词条。
  2. README 顶部新增「M4 收口」章节：按计划 4.6 的六项任务列出落地方式与对应版本（v0.51.0~v0.61.0），并列出明确不做的三项遗留。
  3. `项目开发计划_v0.3.md` 4.6 节补「收口状态（2026-12-22，v0.62.0）」，标注完成范围与转 M5 前置遗留 L1/L2/L3。
- 决定与边界：
  1. 收口范围为「画布内多模态闭环」：上传→AI 建议→用户确认→进入上下文/模板库，确认前不改任何正式成果。
  2. 不计入 M4 的遗留：L1 PPTX/HTML 原生模板拆解、L2 PPTX/HTML 重排导出、L3 解读卡应用映射逐项开关与重跑对比。
  3. v0.61.0 批量上传的页面实测因浏览器工具不可用尚未完成，列入下次补测，不影响接口与自检结论。
- 验证：`node --check` 通过；`python -X utf8 -m studio.selftest` → **319/319 通过，失败 0 项**。
- 备注：本轮只做收口记录与版本号，不改业务逻辑；代码仅本地提交，未推送云端。

### 97. M5 起步：画布就地提意见（v0.63.0）
- 时间：2026-12-22 10:30
- 模块：`studio/{board.py,server.py,__init__.py,selftest.py}`、`studio/selftest_cases_compose.py`（新增）、`studio/web/{board_compose.js（新增）,board_compose.css（新增）,board.js,core.js,index.html,i18n_dict_board.js,i18n_dict_ask.js}`、`README.md`
- 变更：
  1. **后端**：`board.add_opinion()` 新增 `as_constraint` 参数，勾选时同一次保存即写入主创约束清单并给卡片打 `intent_at` 标记；抽出 `_apply_intent()` 供 `to_intent()` 复用；勾选超出 600 字在建卡前直接拒绝，不留半成品。
  2. **接口**：`POST /api/projects/{id}/board/cards` 透传 `as_constraint`。
  3. **前端**：新增 `board_compose.js` 提供就地意见气泡；双击 / 右键画布空白处在鼠标位置打开，按世界坐标落卡；可选 AI 员工、可勾选「同时存为长期约束」与「保存后请 AI 回应」；Esc 关闭、Ctrl/⌘+Enter 保存；工具栏新增「就地提意见」入口。样式独立在 `board_compose.css`，浅/深色共用变量。
  4. **中英界面**：新增气泡内全部文案、按钮、提示与结果提示的英文词条；首页版本标注改为「M5 起步 · v0.63.0」并补英文。
  5. **自检**：新增 `part_board_compose()` 7 项，覆盖按点击坐标落卡、默认不带约束标记、勾选即写入约束清单、已是约束不重复添加、超长拒绝、拒绝后不留卡片。
- 问题与处理：
  1. 浏览器工具仍报「客户端不支持子代理隔离」，页面实测无法执行；改为静态资源 + 接口复验（`board_compose.js`/`board_compose.css` 200、首页已引用新样式与 v0.63.0、坐标 512/368 精确落位、删除后无残留），并把页面实测列入下次补测。
  2. 原生 `dblclick` 会被画布重绘打断（第一次点击会重画 DOM），因此把双击 / 右键监听挂在稳定的 `#view` 上做委托，锚点不随卡片重画失效。
- 验证：`py_compile` 与 4 个 JavaScript `node --check` 通过；`python -X utf8 -m studio.selftest` → **326/326 通过，失败 0 项**（较上轮 +7）。临时项目 `selftest-compose-ui` 与本地服务均已清理。
- 备注：本轮只做「就地提意见」一小步，圈选图纸局部、箭头指向、批注手绘与批量意见留待 M5 后续小步；代码仅本地提交，未推送云端。

### 98. M5：圈选图纸局部批注（v0.64.0）
- 时间：2026-12-22 10:36
- 模块：`studio/{board.py,server.py,__init__.py,selftest.py}`、`studio/selftest_cases_compose.py`、`studio/web/{board_region.js（新增）,board_card.js,board_compose.js,board_compose.css,board.js,core.js,index.html,i18n_dict_board.js,i18n_dict_ask.js}`、`README.md`
- 变更：
  1. **后端**：`add_opinion()` 新增 `region`（图片内 0~1 相对坐标 x/y/w/h）与 `region_of`（来源图片卡）；新增 `_norm_region()`（越界、过小、缺字段一律拒绝）、`_region_phrase()`（人话方位）、`_region_brief()`（限定 AI 只看这一块）；未传关联图时自动继承来源图的路径与标题，并带 `region_url` 供前端裁剪预览。
  2. **上下文打通**：`ask_ai()` 把区域说明并入提示词；`_apply_intent()` 写入长期约束时带方位；`dispatch_note()` 写入工作台执行要求时同样带方位，复跑对账不受影响。
  3. **接口**：`POST /api/projects/{id}/board/cards` 透传 `region` 与 `region_of`。
  4. **前端**：新增 `board_region.js` 负责圈选态与拖选（像素实时预览、松手换算相对坐标，过小自动提示）；图片卡与参考解读卡新增「圈选批注」，圈选态下图片去掉外链避免误跳转；意见气泡显示已圈区域；意见卡显示裁剪预览 + 人话位置（`background-size/position` 按相对坐标裁图，自适应任何缩放）。
  5. **中英界面**：圈选相关文案、位置句式（`左上区域 · 宽 30% × 高 20%`）全部补英文词条与动态句式；版本标注改为「M5 · 圈选批注 · v0.64.0」。
  6. **自检**：新增 `part_board_region()` 8 项。
- 问题与处理：
  1. 浏览器工具仍报「客户端不支持子代理隔离」，页面实测不可用；改为静态资源与接口复验（`board_region.js`/`board_compose.js`/`board_compose.css`/`board_card.js` 均 200、首页已引用新样式），页面实测列入下次补测。
  2. 区域文案是拼出来的句子，整句查词典会失配；改为把「圈注：」与位置句式拆成两个文本节点，并为位置句式加正则词条，保证英文界面也能翻译。
- 验证：`py_compile` 与 5 个 JavaScript `node --check` 通过；`python -X utf8 -m studio.selftest` → **334/334 通过，失败 0 项**（较上轮 +8）。临时项目与本地服务均已清理。
- 备注：本轮只做矩形圈选；自由手绘套索、箭头指向、圈选区域直接触发局部重绘留待 M5 后续小步；代码仅本地提交，未推送云端。

### 99. M5：箭头指向某张卡片（v0.65.0）
- 时间：2026-12-22 10:40
- 模块：`studio/{board_arrows.py（新增）,board.py,server.py,__init__.py,selftest.py}`、`studio/selftest_cases_compose.py`、`studio/web/{board_arrow.js（新增）,board_arrow.css（新增）,board.js,board_card.js,core.js,index.html,i18n_dict_board.js,i18n_dict_ask.js}`、`README.md`
- 变更：
  1. **数据与接口**：新增 `board_arrows.py`，箭头按项目存在 `studio/board_arrows.json`（from_id / to_id / label / 时间），提供列表、新增、删除与按卡清理；新增 `GET/POST /api/projects/{id}/board/arrows` 与 `DELETE .../arrows/{id}`；`board.board_view()` 一并返回箭头。
  2. **一致性约束**：同一对端点只保留一条（重复添加返回 existed），禁止自指，端点卡片必须存在，最多 60 条；`board.delete_card()` 里调用 `drop_for_card()` 清掉悬空箭头。
  3. **前端**：新增 `board_arrow.js`——卡片更多菜单统一新增「拉箭头指向…」（`moreBox()` 一处注入，所有卡片都有），进入箭头模式后其余卡片高亮、点目标卡即连；点箭头先确认再删，Esc 退出；箭头画在既有的 `#board-lines` SVG 里，带箭头标记，跟随平移缩放。
  4. **样式**：新增 `board_arrow.css`（箭头模式提示条、起止卡高亮、连线可点），首页引用。
  5. **中英界面**：箭头入口、提示条、确认文案、结果提示与后端报错全部补英文词条，条数上限用正则词条。
  6. **自检**：新增 `part_board_arrows()` 10 项。
- 问题与处理：
  1. 防死锁：`add_arrow()` 先取卡片清单再拿箭头锁，`drop_for_card()` 在画布锁内取箭头锁，避免与画布模块反向加锁。
  2. 浏览器工具仍报「客户端不支持子代理隔离」，页面实测不可用；改为静态资源与接口复验，页面实测列入下次补测。
- 验证：`py_compile` 与 5 个 JavaScript `node --check` 通过；`python -X utf8 -m studio.selftest` → **344/344 通过，失败 0 项**（较上轮 +10）。临时服务已清理。
- 备注：箭头只表达关系，不进 AI 提示词、不改任何卡片或成果文件；箭头标签编辑、折线与批量关联留待后续小步；代码仅本地提交，未推送云端。

### 100. M5：圈选区域触发局部处理（v0.66.0）
- 时间：2026-12-22 11:05
- 模块：`studio/{board_zoom.py（新增）,board_region.py（新增）,board.py,server.py,__init__.py,selftest.py}`、`studio/selftest_cases_compose.py`、`studio/web/{board_region.js,board_compose.js,board_card.js,i18n_dict_board.js,i18n_dict_ask.js,index.html}`、`README.md`、`项目开发计划_v0.3.md`
- 变更：
  1. **后端**：新增 `board_zoom.py`——按圈选区域把原图裁成独立图片（无图像库：原图 base64 内嵌进自包含 SVG，viewBox 即圈住的那一块），落盘到 `studio/zooms/`，并挂成「局部放大（待确认）」图片卡放在原图右侧；尺寸只解析文件头（PNG IHDR / JPG SOF / SVG viewBox），因此放大图可以再次放大；未圈区域、源卡不存在、无可裁图、原图缺失、超 8MB、格式不支持一律在生成前拒绝。
  2. **一致性**：`board.add_custom_card()` 统一兜底编号与位置，供其它画布能力挂已构造好的卡片；`board.delete_card()` 删放大卡时调 `board_zoom.drop_file()` 只清理自己生成的临时 SVG，原图与其他卡片不受影响。
  3. **拆分**：圈注区域的校验与人话位置说明从 `board.py` 抽到 `studio/board_region.py`（`norm_region` / `region_phrase` / `region_brief`），`board.py` 由 845 行降到 799 行，回到 ≤800 的行数约定。
  4. **接口**：新增 `POST /api/projects/{id}/board/cards/{card_id}/zoom`。
  5. **前端**：圈选后意见气泡新增「放大这一块」；已保存的圈注卡上常驻同一按钮；`board_region.js` 新增 `zoomRegion()` 并统一处理 `[data-bd-zoom-from]` 委托，成功后提示“已在右侧生成局部放大卡，原图未改动”。
  6. **中英界面**：按钮、结果提示、卡片标签、后端 8 条报错文案与「从《X》圈出的区域生成，原图未改动」「X · 局部放大」两条正则词条全部补齐；首页版本标注改为「M5 · 局部放大 · v0.66.0」并补英文。
  7. **自检**：新增 `part_board_zoom()` 11 项，覆盖区域单独成图并挂卡、默认待确认且不改原图、裁切尺寸正确、放大图可直接打开、原图完好、放大图上可继续放大、未圈区域拒绝、源卡不存在拒绝、删卡清临时裁图、清卡后原图仍在。
- 问题与处理：
  1. 无 Pillow 条件下要“真裁图”：改为生成自包含 SVG（原图 base64 + viewBox 裁到像素坐标），浏览器可直接显示并作为画布图片卡，同时天然支持对放大图再放大（解析自己的 viewBox）。
  2. 防循环导入：`board_zoom` 顶层导入 `board`，反向只在 `board.delete_card()` 内延迟导入 `board_zoom`；区域工具抽到无依赖的 `board_region`，两边共用无环。
  3. 浏览器工具仍报「客户端不支持子代理隔离」，页面实测不可用；改为静态资源与接口复验（新端口起服务：`/api/health` 为 0.66.0、`/static/board_region.js` 200、首页含 v0.66.0、英文词条含 Region zoom），页面实测列入下次补测；另发现 8765 端口有上一轮遗留的旧服务进程，本轮改用 8766 复验后已停止本轮服务。
- 验证：`py_compile`（5 个后端文件）与 4 个 JavaScript `node --check` 通过；`python -X utf8 -m studio.selftest` → **355/355 通过，失败 0 项**（较上轮 +11）；`board.py` 799 行、`board_zoom.py` 142 行、`board_region.py` 48 行。
- 备注：本轮做的是“裁出来单独看”，不含圈选区域直接重绘（生成新方案图）、自由套索与多区域合并；代码仅本地提交，未推送云端。

### 101. M5：AI 先回执再执行（v0.67.0）
- 时间：2026-12-22 11:40
- 模块：`studio/{board_receipt.py（新增）,board_assets.py（新增）,board.py,server.py,__init__.py,selftest.py}`、`studio/selftest_cases_compose.py`、`studio/web/{board_receipt.js（新增）,board_receipt.css（新增）,board_card.js,board.js,core.js,index.html,i18n_dict_board.js,i18n_dict_ask.js}`、`README.md`、`项目开发计划_v0.3.md`
- 变更：
  1. **后端**：新增 `board_receipt.py`——`make_receipt()` 只让 AI 回四行（理解 / 准备改 / 影响 / 不动）就停手，模型没按 JSON 回答或未配模型时用卡片本身信息生成兜底回执；`confirm_receipt()` 支持先改文字再确认，重复确认直接拒绝；回执写在意见卡的 `receipt` 字段上。
  2. **闸门**：`board.ask_ai()` 在回执存在且未确认时抛错“回执还没确认”，执行成功后把回执标为 `done`；`board.set_receipt()` 负责写入回执并保持锁一致。
  3. **接口**：新增 `POST /api/projects/{id}/board/cards/{cid}/receipt` 与 `.../receipt/confirm`。
  4. **拆分**：资产清单 `board_assets()` 从 `board.py` 抽到 `studio/board_assets.py`（50 行），`board.py` 由 799 行到 768 行，给回执逻辑留出空间且不破 ≤800。
  5. **前端**：新增 `board_receipt.js` + `board_receipt.css`——回执块四行在待确认态可改写，按钮「确认回执并执行」确认后立即请 AI 执行；意见卡主按钮按状态切换（无回执→先请 AI 回执、待确认→回执块内确认、已确认→请 AI 回应），更多菜单新增「重新回执」。
  6. **中英界面**：按钮、状态、四行标题、结果提示与后端 5 条报错全部补英文词条；首页版本标注改为「M5 · 先回执再执行 · v0.67.0」并补英文。
  7. **自检**：新增 `part_board_receipt()` 12 项。
- 问题与处理：
  1. `board.py` 已到 799 行，再加回执逻辑会破 800 行约定：把自包含的资产清单函数整体抽到 `board_assets.py`，`server.py` 改调新模块，行数回落到 768。
  2. 无模型或模型不按格式答时，回执不能变成空白：改为读取意见卡正文、区域方位与关联图标题生成兜底回执，`source` 字段区分 `ai` / `offline`。
  3. 浏览器工具仍报「客户端不支持子代理隔离」，页面实测不可用；改为静态资源与接口复验，页面实测列入下次补测。
- 验证：`py_compile`（6 个后端文件）与 4 个 JavaScript `node --check` 通过；`python -X utf8 -m studio.selftest` → **367/367 通过，失败 0 项**（较上轮 +12）。
- 备注：本轮只做“先回执、确认后执行”这一环；回执驱动的自动改图、撤销/重做、多轮回执差异对比留待后续小步；代码仅本地提交，未推送云端。

### 102. M5：圈选区域直接局部重绘（v0.68.0）
- 时间：2026-12-22 12:15
- 模块：`studio/{board_redraw.py（新增）,board.py,board_zoom.py,server.py,__init__.py,selftest.py}`、`studio/selftest_cases_compose.py`、`studio/web/{board_redraw.js（新增）,board_region.js,board_compose.js,board_card.js,i18n_dict_board.js,i18n_dict_ask.js,index.html}`、`README.md`、`项目开发计划_v0.3.md`
- 变更：
  1. **后端**：新增 `board_redraw.py`——`create_redraw()` 用圈选区域 + “要怎么改”的文字请生图模型只画这一块（提示词写明区域方位、只改这一块、周边衔接自然、不要文字水印），按圈选矩形的真实像素尺寸缩放对齐后贴回原图**副本**，存成 PNG 挂「局部重绘（待确认）」卡片放在原图下方；卡上记录 `redraw_prompt`、`redraw_source`（ai/offline）、`redraw_model`。
  2. **离线兜底**：未配生图模型或调用失败时，输出「重绘标注（待确认）」——在原图副本上把要重绘的范围加半透明色块与描边，卡片说明写明“暂未配置模型”，不伪造重绘效果。
  3. **拒绝项**：没圈区域、没写要怎么改、源卡不存在、原图缺失、非位图（含放大用的裁切示意 SVG）、超过 12MB，均在生成前报错。
  4. **接口**：新增 `POST /api/projects/{id}/board/cards/{cid}/redraw`。
  5. **一致性**：`board_zoom._card_rel()` 改为公开的 `card_rel()` 供重绘复用；`board.delete_card()` 增补 `redraw_rel` 清理（延迟导入 `board_redraw`，避免循环）。
  6. **前端**：新增 `board_redraw.js`——气泡「重绘这一块」用气泡里的意见当要求、圈注卡上用卡片正文；成功后按来源给出不同提示（已生成重绘卡 / 未配模型已标出范围）。
  7. **中英界面**：按钮、结果提示、两种卡片标签、后端 5 条报错与「X · 局部重绘」正则词条全部补英文；首页版本标注改为「M5 · 局部重绘 · v0.68.0」。
  8. **自检**：新增 `part_board_redraw()` 10 项。
- 问题与处理：
  1. 自检断言图片是 PNG 时，`_req()` 会用 `errors="replace"` 解码二进制，`\x89P` 比不到；改判前 8 个字符里是否含 `PNG`，重跑通过。
  2. 放大卡是自包含 SVG（非位图），Pillow 打不开：明确拒绝并提示“请在原图上圈选重绘”，不静默失败。
  3. 未配生图模型时不能假装生成：改为输出标注图并在卡片与提示里写明原因。
  4. 浏览器工具仍报「客户端不支持子代理隔离」，页面实测不可用，改为静态资源与接口复验。
- 验证：`py_compile`（6 个后端文件）与 5 个 JavaScript `node --check` 通过；`python -X utf8 -m studio.selftest` → **377/377 通过，失败 0 项**（较上轮 +10）。
- 备注：本轮重绘依赖生成图片模型的实际能力，效果受模型影响；不含“多版本重绘并排比较”与“重绘后回写成果”，留待后续小步；代码仅本地提交，未推送云端。

### 103. M5：画布撤销 / 重做与操作历史（v0.69.0）
- 时间：2026-12-22 12:50
- 模块：`studio/{board_history.py（新增）,board.py,board_arrows.py,server.py,__init__.py,selftest.py}`、`studio/selftest_cases_compose.py`、`studio/web/{board_history.js（新增）,board_history.css（新增）,board.js,board_bind.js,core.js,index.html,i18n_dict_board.js,i18n_dict_ask.js}`、`README.md`、`项目开发计划_v0.3.md`
- 变更：
  1. **后端**：新增 `board_history.py`——`snapshot()` 取当前卡片 + 箭头，`record()` 在改动成功后压一步（最多 30 步，并清空重做分支），`undo()` / `redo()` 整份还原并互换栈，`state()` 给出可撤销/可重做与最近 12 步，`label_of()` 把接口路径翻成人话步骤名。
  2. **通用挂钩**：`server.py` 在 `_handle` 里对 `/api/projects/{id}/board/**` 的 POST/DELETE 先取快照，响应 200 才记一步；`_send()` 记录状态码用于判定成功。撤销/重做接口不参与记录。
  3. **一致性**：`board.replace_cards()`、`board_arrows.replace_arrows()` 提供整份替换；只写清单，不动任何图片文件。
  4. **接口**：`GET /api/projects/{id}/board-history`、`POST .../board-history/undo`、`POST .../board-history/redo`。
  5. **前端**：新增 `board_history.js` + `board_history.css`——工具栏「撤销」「重做」「操作历史」，抽屉列出最近 12 步（标签 + 时间）；撤销/重做后统一 `applyBoard` 并由服务端返回最新历史状态。
  6. **中英界面**：按钮、提示、抽屉文案、后端 2 条报错与「已撤销：X」「已重做：X」两条正则词条补齐；首页版本标注改为「M5 · 撤销重做 · v0.69.0」。
  7. **自检**：新增 `part_board_history()` 8 项。
- 问题与处理：
  1. 撤销需要“改动前”的状态，但改动分散在几十个接口：改为在 HTTP 层统一挂钩（成功才记），避免逐个业务函数埋点、也避免失败操作污染历史。
  2. 只快照卡片会漏掉箭头：快照同时包含箭头清单，撤销一并还原。
  3. 撤销后再做新改动必须清空重做分支，否则会把过期状态套回来：`record()` 记录时清空 redo，并加了自检项验证。
  4. 浏览器工具仍报「客户端不支持子代理隔离」，页面实测不可用，改为静态资源与接口复验。
- 验证：`py_compile`（6 个后端文件）与 4 个 JavaScript `node --check` 通过；`python -X utf8 -m studio.selftest` → **385/385 通过，失败 0 项**（较上轮 +8）。
- 备注：长期约束、工作台步骤与任务记录不参与回滚；撤销不清理历史遗留的临时图片（无害）；代码仅本地提交，未推送云端。

### 104. M5：性能与易用性优化（v0.70.0）
- 时间：2026-12-22 13:30
- 模块：`studio/__init__.py`、`studio/selftest.py`、`studio/selftest_cases_compose.py`、`studio/web/{board_ux.js（新增）,board_ux.css（新增）,board.js,board_card.js,i18n_dict_board.js,i18n_dict_ask.js,index.html}`、`README.md`、`项目开发计划_v0.3.md`
- 变更：
  1. **图片分级加载**：图片卡 `<img>` 增加 `loading="lazy" decoding="async"`，画布打开时不再一次性加载全部大图。
  2. **卡片隔离重绘**：`board_ux.css` 给 `.bcard` 加 `contain: layout style`，单卡改动只影响自身布局与样式计算；未用 paint 隔离以免裁掉阴影与徽标。
  3. **卡片多时提示**：`perfHintHtml()` 在超过 80 张时显示“图片滚动到位再加载，拖动更顺”，避免误判卡死。
  4. **空画布引导**：`guideHtml()` 三步（提意见 → 圈局部 → 先回执再执行）+ 快捷键行，替换原来的一句空态文案。
  5. **快捷键**：`bindShortcuts()` 支持 `Ctrl/⌘ + Z` 撤销、`Ctrl/⌘ + Shift + Z` 与 `Ctrl + Y` 重做、`Esc` 退出圈选/箭头并收起工具与历史抽屉；在 input/textarea/select/contentEditable 内不抢键。
  6. **中英界面**：引导三步、快捷键行、卡片多提示（含一条正则词条）全部补英文；首页版本标注改为「M5 · 性能与引导 · v0.70.0」。
  7. **自检**：新增 `part_board_ux()` 7 项（静态资源与页面引用检查）。
- 问题与处理：
  1. 首版自检把“引导文案在首页”写错了判断（文案其实在 `board_ux.js`，首页只引 CSS）：改为分别检查首页引用样式、`board_ux.js` 含三步引导与快捷键关键字。
  2. 想用 `content-visibility: auto` 做离屏跳过渲染，但箭头锚点依赖 `getBoundingClientRect()`，离屏卡尺寸会被估算导致箭头错位：改用 `contain: layout style`（不影响测量），并如实记录取舍。
  3. 浏览器工具仍报「客户端不支持子代理隔离」，真实点击与滚动性能不可实测：本轮英文说明与文档明确写为“静态资源与接口复验”，性能结论只到实现层面。
- 验证：`node --check`（4 个前端文件）与 `py_compile` 通过；`python -X utf8 -m studio.selftest` → **392/392 通过，失败 0 项**（较上轮 +7）。
- 备注：本轮为前端体验优化，无接口变更；真实浏览器的滚动/拖动实测仍待补；代码仅本地提交，未推送云端。

### 105. M5：真实浏览器走查与移动端适配（v0.71.0）
- 时间：2026-12-22 15:10
- 模块：`studio/__init__.py`、`studio/selftest.py`、`studio/selftest_cases_compose.py`、`studio/web/{board_mobile.css（新增）,index.html,i18n_dict_ask.js}`、`README.md`、`项目开发计划_v0.3.md`
- 变更：
  1. **真实点击走查**：新增临时脚本（`.tmp_walk/`，走查后删除）用 Chrome headless + DevTools 协议发真实鼠标事件，点「进阶模式 / 操作历史 / 撤销 / 中英切换」，逐个核对按钮文案、抽屉开关、提示条与英文版本行。
  2. **四档尺寸实量**：`Emulation.setDeviceMetricsOverride` 强制 1440 / 768 / 390 / 360，读取 `scrollWidth`、区块高度与按钮高度，横向溢出均为 0。
  3. **移动端样式表 `board_mobile.css`**：窄屏（≤820px）顶部导航改一行横滑、顶栏并一行并隐藏副标题、项目标签让位给下拉、隐藏画布次要说明；手机（≤520px）画布 56vh、卡片 218px；小屏（≤400px）按钮再收一档。
  4. **触摸与按钮**：画布、圈选框、圈选图统一 `touch-action: none`；窄屏工具栏/卡片/气泡/抽屉按钮 ≥40px 高。
  5. **自检**：新增 `part_board_mobile()` 8 项（样式表可访问、两个断点、触摸不滚、侧栏横滑、按钮高度、输入条收紧、首页引用）。
- 问题与处理：
  1. Chrome headless 最小窗口宽约 500px，`--window-size=390,844` 实际拿到 `innerWidth=500`，等于没测到手机：改用 CDP `Emulation.setDeviceMetricsOverride`（`mobile: true`）强制 390，才拿到真实数值。
  2. 走查首版用 `#knowledge`、`#inbox` 切页，结果三页内容完全相同：真实路由名是 `kb / team / skills / plugins / doctor`，未知 hash 会按设计回落到画布，不是缺陷；换成真实路由名后八页均有内容。
  3. 截图工具上传失败（`media resource upload failed`），无法人眼看图：改为在页面内量测 `getBoundingClientRect` + `elementFromPoint`，用“点击命中元素 id 是否就是要点的按钮”客观证明没被遮挡。
  4. 首测量到 390px 宽下画布顶部在 y=727（视口 844）、且被固定输入条压住：按“侧栏压缩 → 顶栏并一行 → 项目标签让位”三步降到 y=487；输入条 138px → 105px。
- 验证：`python -X utf8 -m studio.selftest` → **400/400 通过，失败 0 项**（较上轮 +8）；真实浏览器 1440/768/390/360 四档量测通过，八页点击走查通过。
- 备注：触摸手势仅在 Chrome 设备模拟下验证，未上真机；横屏手机与画布手势冲突未专项调优；临时脚本与截图已清理，代码仅本地提交，未推送云端。

### 106. M5：新旧差异对比与合并（v0.72.0）
- 时间：2026-12-22 16:05
- 模块：`studio/board_candidate.py`、`studio/server.py`、`studio/web/{board_compare.js,board.js,core.js,styles.css,index.html,i18n_dict_ask.js}`、`studio/{__init__.py,selftest.py,selftest_cases_compose.py}`、`README.md`、`项目开发计划_v0.3.md`
- 变更：
  1. **后端** `board_candidate.py` 新增 `MERGE_MAX_LINES=200` / `MERGE_MAX_CHARS=2500`、`_pair()`、`_brief()`、`merge_plan()`、`merge()`：逐行去重并标出来源，默认保留我的；按勾选生成该谱系内版本号递增的新候选，记 `merged_from` 与 `merged_note`，原件与两版原文不动。
  2. **接口**：`GET /api/projects/{pid}/board/cards/{cid}/merge-plan?other={oid}`、`POST /api/projects/{pid}/board/cards/{cid}/merge`（body `other_id` + `lines`）。
  3. **前端**：`board_compare.js` 重写为「比较 + 合并」两块；比较栏在两栏时多出「合并这两版」；合并面板逐行勾选、标 `共有/只有我的/只有新建议`，提供 `只留我的` 与 `全选`；`board.js` 引入 `boardMergeHtml()` 并渲染；`core.js` 新增 `S.boardMerge`；`styles.css` 补 `.bmerge-*` 样式。
  4. **自检**：新增 `part_board_merge()` 11 项，含「不留痕迹」清理。
- 问题与处理：
  1. 首版真实走查点击「合并这两版」失败（`hit` 为空、面板不出现）：诊断为按钮 rect 的 y=570 超出脚本窗口视口高度 485（headless 默认 800×600），**不是 UI 缺陷**。改为先 `Emulation.setDeviceMetricsOverride(1440×900)`、点击前 `scrollIntoView`，复测命中按钮本身并通过。
  2. 走查脚本清理段原本用空 id 兜底，若造卡失败会把项目卡片全删：改为造卡失败时跳过清理并写明原因。
  3. 编辑 `board_candidate.py` 时误把 `_lines()` 与 `compare()` 拼到同一行导致 `SyntaxError`：`py_compile` 立刻发现并修复。
- 验证：`python -X utf8 -m studio.selftest` → **411/411 通过，失败 0 项**（较上轮 +11）；headless Chrome 真实点击全链路通过（面板 4 行 / 默认勾 3 行 / 新建议独有 1 行未勾 / 只留我的仍 3 行 / 合并后多 1 张候选 / 面板收起 / 提示文案正确 / 测试卡清理）。
- 备注：合并为按行拼接，不做字级改写；AI 重跑前的「影响范围提示」留待下一轮；临时脚本目录 `.tmp_merge` 已删除；仅本地提交，未推送。

### 107. M5：重跑前的影响范围提示（v0.73.0）
- 时间：2026-12-22 17:20
- 模块：`studio/rerun_impact.py`（新增）、`studio/server.py`、`studio/web/{rerun_impact.js（新增）,workbench.js,board_flow.js,styles.css,i18n_dict_board.js,index.html,i18n_dict_ask.js}`、`studio/{__init__.py,selftest.py,selftest_cases_rerun.py（新增）}`、`README.md`、`项目开发计划_v0.3.md`
- 变更：
  1. **后端只读接口**：`rerun_impact.impact()` 汇总这一步名称、拦住原因（任务在跑/待确认）、成果与卡片保留数量；`GET /api/projects/{pid}/steps/{sid}/rerun-impact`。不改任何文件。
  2. **前端确认弹层**：`rerun_impact.js` 的 `askRerun(stepId, run)` 先取影响范围，被拦住直接 toast 原因不弹层；弹层列出「只重跑这一步」「你改过的成果/卡片/合并版/候选都不会动」「成果共 N 项可回看历史」，两个按钮「先不重跑」「确认重跑这一步」。
  3. **两处入口统一**：工作台 `.step-rerun` 与画布 `data-bf-rerun` 改为先 `askRerun` 再执行原逻辑。
  4. **文案双语**：12 条加到 `i18n_dict_board.js`（含 `{n}`/`{name}` 占位）。
  5. **自检**：新增 `selftest_cases_rerun.py` 的 `part_rerun_impact()` 10 项。
- 问题与处理：
  1. `rerun_impact.py` 首版用 `import board` 绝对导入导致 `ModuleNotFoundError: No module named 'board'`：改为包内相对导入 `from . import board, board_output, skills, tasks`。
  2. 自检初稿用步骤 id `design` 之外先猜的几个 id，改为查 `skills.py` 的真实步骤 id 后固定用 `draw`（无副作用、真实存在）。
  3. 走查里拿不到 `core.S.task`（重跑后任务对象由工作台模块内部维护）→ 无法自动取消任务；确认任务只在内存（`_TASKS`），服务停止即清空，检查项目目录无 task 持久文件，无残留。
- 验证：`python -X utf8 -m studio.selftest` → **421/421 通过，失败 0 项**（较上轮 +10）；headless Chrome 真实点击：弹层标题/3 条清单/两个按钮正确，点「先不重跑」后重跑请求为 0（仅 1 次 impact 查询），再点确认后记录到且仅记录到 `/api/projects/riverfront-creative-center/steps/parse/rerun`。
- 备注：本轮只做「提示 + 确认」，未做重跑前自动备份成果快照；临时目录 `.tmp_rerun` 已删除；仅本地提交，未推送。

### 108. M5：深色主题补齐与视觉规范（v0.74.0）
- 时间：2026-12-22 19:40
- 模块：`studio/web/{theme.css,styles.css,index.html,i18n_dict_ask.js}`、`studio/{__init__.py,selftest.py,selftest_cases_theme.py（新增）}`、`docs/visual-spec-v1.html`（新增）、`README.md`、`项目开发计划_v0.3.md`
- 变更：
  1. **纠正判断**：深色/高对比两套覆盖与三态切换（`theme.css` + `theme.js` + 首页 `#btn-theme`）早已存在，真实鼠标点三次复核——浅色 → 深色 → 高对比 → 浅色，`--bg` 计算值 `#f4f3ef → #0f161d → #ffffff`，`localStorage["kbitai.theme"]` 依次写入 dark / contrast / light。本轮真正要修的是 v0.70 之后新增组件写在主题层之后、暗色下仍为浅底。
  2. **浅色令牌补齐**：`styles.css` 的 `:root` 新增 `--soft / --field / --ink-2 / --line-2 / --warm-bg / --warm-line / --warm-ink` 七项（此前只在深色与高对比定义，浅色下引用即失效变透明）。
  3. **深色补漏**：`theme.css` 末尾新增两段——`[data-theme="dark"]` 与 `[data-theme="contrast"]` 下的 `.bmerge-row.mine/.new/.both`、`.bmerge-legend/.bmerge-foot`、`.bmerge-tag`、`.bassets/.bassets-bar/.basset-tab/.basset-item`、`.blin*`、`.binsp-stale`、`.bcard.reference .bcard-head`、`.bcmp-bar/.bcmp-diff` 分隔线。
  4. **视觉规范交付物**：新增 `docs/visual-spec-v1.html`（中英同页，无外部依赖），含四原则、三套色板与色块、九级字号、间距圆角阴影、组件规则表、三主题令牌对照表、实测对比度表、八条禁止事项与本轮落地清单。
  5. **自检**：新增 `selftest_cases_theme.py` 的 `part_theme()` 11 项，并在 `selftest.py` 登记到 `PART_ORDER` 末尾。
- 问题与处理：
  1. 首轮浏览器扫描结果"整页全白"：脚本连点三次主题按钮后已回到浅色，扫描自然全白——改成"先停在深色再扫"，并打印扫描前主题名做校验。
  2. `.basset-item` 在浅色下量到边框色等于文字色：探针里该元素恰好是 `.bassets-list` 的 `:last-child`，命中 `border-bottom: 0`，计算色回落为 currentColor，属探针构造问题，非样式缺陷。
  3. 高对比段与深色段必须成对补，否则漏一套主题；已按"同一批选择器两组都写"的方式落地，并加自检项盯住。
- 验证：`python -X utf8 -m studio.selftest` → **432/432 通过，失败 0 项**（较上轮 +11）；headless Chrome 逐页深色扫描（8 页，背景亮度 > 0.55 判为浅底）仅剩自定义 Logo 白底块 1 处（有意保留），其余 0 处；临时插入合并面板/资产面板/谱系面板/过期提示/参考卡/引导卡同类结构，三套主题计算色均正确（深色 `#152a3d / #33260f / #232f3a`，高对比 `#ffffff`/`#000000`，浅色保持原样）。
- 备注：`board_compose.css / board_arrow.css / board_receipt.css / board_history.css / board_ux.css / board_mobile.css` 从一开始只用令牌，量测确认零漏网，未改动；自定义 Logo 白底块保留（多色彩标在深底上不可读）；临时脚本与 Chrome 配置目录在 `%TEMP%\kbitai_theme`，已删除；仅本地提交，未推送。

### 109. M5：重跑前自动备份成果快照（v0.75.0）
- 时间：2026-12-22 20:05
- 模块：`studio/rerun_snapshot.py`（新增）、`studio/tasks.py`、`studio/rerun_impact.py`、`studio/server.py`、`studio/web/{rerun_impact.js,styles.css,i18n_dict_board.js,index.html,i18n_dict_ask.js}`、`studio/{__init__.py,selftest.py,selftest_cases_snapshot.py（新增）}`、`README.md`、`项目开发计划_v0.3.md`
- 变更：
  1. 新增 `rerun_snapshot.py`：`plan()` 只读列出会备份哪些文件；`capture()` 把这一步现有成果整份复制到 `studio/rerun_snapshots/<时间戳>-<步骤>/files/` 并写 `meta.json`（清单 + 大小 + 步骤名 + 时间）；`capture_many()` 给下游多步用；`list_snapshots()` 按步骤过滤；`restore()` 只按快照内相对路径覆盖回去，并做 `relative_to` 越界校验；`_prune()` 每步最多留 5 份。
  2. `tasks.start_step` / `start_downstream`：**先 capture 再 start_task**（否则可能抄到新产物），把快照信息挂到返回的 `task.snapshot(s)`，并在任务日志追加“已先备份 N 个成果文件”。
  3. `rerun_impact.impact()` 增加 `backup: {will_backup, names, latest}`。
  4. `server.py` 新增两条路由：`GET /api/projects/{pid}/steps/{sid}/rerun-snapshots`、`POST /api/projects/{pid}/rerun-snapshots/{id}/restore`。
  5. `rerun_impact.js`：清单加“重跑开始前会先把这一步现有 {n} 个成果文件备份一份…”，底部加“上次重跑前的备份：{time} · {n} 个文件 + 还原到那一版”，还原成功 toast 后刷新页面；`styles.css` 加 `.rerun-backup`；`i18n_dict_board.js` 补 4 条中英词条。
  6. 自检新增 `part_rerun_snapshot()` 14 项。
- 问题与处理：
  1. 快照起初放在 `start_task` 之后 → 任务线程可能已写入新文件，快照内容不可信；改为起跑前复制并写明原因。
  2. 自检“最多留 5 份”失败（实测 8 份）：`_prune` 用 `endswith("-parse")` 认目录，同一秒内多次备份会带 `-2/-3` 后缀，后缀目录被漏掉；改为正则 `-parse(-\d+)?$` 并按目录 mtime 倒序保留 5 份。
  3. 自检打印编号与已有分区撞号（都是 `3g.`），改为 `3h.`。
- 验证：`python -X utf8 -m studio.selftest` → **445/445 通过，失败 0 项**（+14）；headless Chrome 真实点击「重跑这一步」：弹层四条说明正确，底部显示“上次重跑前的备份：2026-12-22 11:52:42 · 2 个文件”与「还原到那一版」，点「先不重跑」后弹层关闭且未发重跑请求。
- 备注：实验期间造的 `riverfront-creative-center` 快照已在脚本收尾删除，项目里不留测试痕迹；`projects/*/studio/rerun_snapshots/` 属运行期数据，不纳入版本管理；临时脚本在 `%TEMP%\kbitai_snap`，已删；仅本地提交，未推送。

### 110. M5：真机触摸手势、横屏手机与 120 卡性能实测（v0.76.0）
- 时间：2026-12-22 20:35
- 模块：`studio/web/{board.js,board_bind.js,board_mobile.css,board_ux.js,index.html,i18n_dict_ask.js}`、`studio/{__init__.py,selftest.py,selftest_cases_gesture.py（新增）}`、`README.md`、`项目开发计划_v0.3.md`
- 变更：
  1. **双指捏合缩放**：`board.js` 的 `bindBoardPointer()` 增加 `pts` 指针表与 `startPinch()`，两指按下记 `{z0, d0, cx, cy, tx0, ty0}`；移动时 `z = clamp(z0 * 当前指距 / d0, 0.4, 2.2)`，并按两指中点锚定（`wx = (cx - rect.left - tx0) / z0`，`tx = midX - rect.left - wx * z`），缩放时手指下的内容不跑位。
  2. **手机单指手势分工**：窄屏（≤820px）单指竖向滑动改为 `window.scrollBy(0, -dy)` 翻页面，横向滑动才平移画布；桌面与平板仍是整块平移。抬指时把剩下那根手指转成平移，不会卡住。
  3. **只跟按下那根手指**：pan 状态记录 `pid`，移动时 `ev.pointerId !== d.pid` 直接返回，第二根手指不再把画布带偏。
  4. **横屏手机专项**：`board_mobile.css` 新增 `@media (max-height: 480px) and (orientation: landscape)`，压缩 `.main` 内边距、隐藏 `.subtitle` 与引导卡、把入口条/工具栏压成单行横滑，画布 `height: calc(100vh - 168px); min-height: 220px`，解决横屏时画布底边超出屏幕的问题。
  5. **手势提示**：`board_ux.js` 引导卡加一行 `.guide-touch`（仅窄屏显示）：单指横拖移动画布 · 单指竖滑翻页面 · 双指捏合缩放。
  6. **自检**：新增 `selftest_cases_gesture.py` 的 `part_gesture()` 9 项，并在 `selftest.py` 登记到 `PART_ORDER`（打印编号 `4z.`）。
- 问题与处理：
  1. 最初给 `.board-stage` 用 `touch-action: pan-y` 想"交给浏览器滚页"，实测第二根手指的事件被浏览器吞掉，捏合退化成平移（transform 只出现 `translate(-60px)`，没有 scale）；改回 `touch-action: none` 并让 JS 自己算滚动，双指与单指手势才都正常。
  2. 手势测点一开始落在底部 AI 输入条（dockTop 729）上，测出"页面滚了画布也动了"的假象；改到画布内 `left+40 / top+70`，并在滚动后重新取画布矩形再测捏合。
  3. 捏合一度测出 `scale(1)`：滚动后旧坐标已失效，且 pan 未绑 pointerId 被第二根手指带偏；补 `pid` 过滤 + 重取坐标后实测 `scale(2.2)`。
  4. 自检项"双指捏合缩放已实现"断言写成 `mode === "pinch"`（源码里只有 `mode: "pinch"` 与 `!== "pinch"`），改为匹配 `mode: "pinch"` 后通过。
- 验证：`python -X utf8 -m studio.selftest` → **454/454 通过，失败 0 项**（+9）。真机口径量测（Chrome CDP 触摸事件 + 设备模拟）：竖屏 390×844 单指上滑页面滚动 `0 → 176` 且画布位移变化 `false`；单指横拖画布 `translate(136px,40px) scale(1)`；双指 `scale(1) → 2.2`（`translate(191.2px,-44.13px)`）；横屏 844×390 画布 `stageTop 277 → 164`、`stageBottom 737 → 386`（≤ 390 不超出）、工具栏高 `144 → 72`、横向 `overflowX 0`；120 张卡片项目首屏渲染 `<0.1s`，拖动 60 帧 `fps 60`、最长单帧 `17ms`。
- 备注：量测用的 `_perf-120` 项目与测试产生的 `board_history.json` 已删除，项目目录不留测试数据；临时脚本 `%TEMP%\kbitai_ux`（`measure.py` / `probe.py`）已清理；计划内 §4.7 剩余项至此清空，仅留"iOS Safari / Android Chrome 真机复验"作为可选后续；仅本地提交，未推送。
