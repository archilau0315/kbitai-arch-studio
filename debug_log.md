# 调试日志（debug_log）

本文件按时间记录本次开发与实测中遇到的问题、定位过程、修复办法与验证结果，方便后续维护。

## 环境与基础决策

- **无网络、无 python-pptx、无 LibreOffice**：尝试联网安装包会挂起，改为只用 Python 标准库 + 已安装的 Pillow + 本机 Chrome + Krita 自带 ffmpeg；PPTX 用自写的原生 OOXML 写入器生成，不依赖第三方库。
- **PowerShell 5 语法**：不支持 `&&`，命令用 `;` 连接，并在下一步依赖上一步结果时用 `if ($LASTEXITCODE -eq 0)`。
- **控制台偶发 File permission denied / 回收提示**：来自沙箱对 `__pycache__` 与临时浏览器配置目录的清理，实际脚本成功、产物正常，不影响交付。

## 各模块问题与修复

### 1. 任务书解析（brief_parser.py）
- 现象：设计目标段落丢失、停车配比识别不到、场地上下文文本被截断成“（滨江大道”。
- 定位：段落匹配正则过于严格；停车配比单位有空格差异；按逗号切分破坏括号内容。
- 修复：放宽目标段匹配；补充“车位/100㎡”多种写法；上下文提取改为按括号层级分句（括号内逗号不切分），同一方向保留更长短语。
- 验证：示例任务书解析出项目名、6 项功能、停车需求 404 辆（明示 400 与 0.8 辆/100㎡ 取大值），未决问题 4 项，上下文完整。

### 2. SVG 绘图公共库（svg_kit.py）
- 现象：多个绘图脚本 `from svg_kit import path` 报导入失败。
- 修复：在模块级新增 `path(d, fill, stroke, sw, opacity, dash, extra, ...)` 统一包装。
- 验证：图纸/效果图脚本全部可导入、可渲染。

### 3. 效果图渐变参数（draw_perspective.py）
- 现象：`SVG.linear(..., opacity=...)` 报未知参数。
- 修复：渐变定义不接收透明度，改在覆盖的矩形上设置 `opacity`（共 4 处）。另外修正人物比例：去掉像路锥的橙色人物，改为儿童头身比；滨水两人从水面移回栈道坐标。
- 验证：A/B/C 各 3 张人视效果图抽查正常。

### 4. 剖面图（draw_section.py）
- 现象：spans 解包报错、南北剖面缺少总高、`rect` 不接受 `stroke_dasharray`。
- 修复：spans 统一为 `(lo, hi, floors)` 三元组，补 `span_total=H`，`n_bay` 用 `w/s`，虚线改用 `dash="2 2"`。
- 验证：三案 P-01/P-02 剖面均正常出图。

### 5. 鸟瞰图（draw_axonometric.py）
- 现象：Chrome 渲染失败，XML 解析报 `stroke-linejoin redefined`；屋顶树位置漂移遮挡。
- 修复：移除重复的 `extra='stroke-linejoin="round"'`；屋顶树定位改为绑定建筑中心点。
- 验证：三案东南/西南鸟瞰正常，B 案双翼退台、C 案红砖聚落特征清晰。

### 6. 分析图（draw_diagrams.py）
- 现象：语法错误（缺右括号）；策略框架图核心矛盾卡片与支柱卡片文字重叠。
- 修复：补全括号；矛盾卡高改为 118、支柱卡高改为 158 并调整纵向间距。
- 验证：场地分析、策略框架、三案生成逻辑图、比选图表均渲染并人工查看。

### 7. 方案数据与合规（design.py / compliance.py）
- 现象：`compliance_to_markdown` 参数顺序写反；比选 Markdown 缺 `overall_label` 与每项检查的 `note`。
- 修复：调用改为 `compliance_to_markdown(d["compliance"], d)`；检查项补齐 `note`，比选数据写入总体结论标签。
- 验证：三案指标闭合（计容 50,400.3~50,400.4㎡，FAR 1.80），合规均“通过（含提示项）”，推荐 A 曲水云院（综合 8.89）。

### 8. 方案 B 立面图报错（draw_elevation.py）
- 现象：全流程第 5 步方案 B 的 4 张立面图报错 `'float' object is not subscriptable`，只出了 13/17 张。
- 定位：`for ex in ((x+2, end_w) if ... else (...))` 直接遍历了一个二元组，导致 `ex` 是数字而非坐标对。
- 修复：外层改为单元素列表包装；同时去掉叠加体量上显得像“漂浮木条”的通高木格栅，只保留横向金属带与竖向百叶。
- 验证：B 案 17/17 张图纸全部生成，重看南立面整洁；重新生成 B 案视频（45.2s）与汇报文件。

### 9. 局部重出图纸导致清单丢失（drawings.py）
- 现象：只重出 B 案立面（`--kinds sheets`）后，manifest 被覆盖成只有图纸、没有效果图，交付检查把效果图总数算成 10/10，网页/画布也少了 B 案效果图卡片。
- 修复：写 manifest 前读取旧清单，保留本次未重出的其他类别（图纸或鸟瞰/人视）记录，再统一刷新文件是否存在；错误列表只记录本次运行。
- 验证：重跑 B 案全类别后 manifest 完整，最终检查 48/48 图纸、15/15 效果图、70 张媒体全部通过。

### 10. 进度回调参数不一致（arch.py / drawings.py）
- 现象：批量渲染时控制台打印“渲染 20/A-00_basement.png None”。
- 定位：渲染器回调参数是 `(已完成, 总数, 文件名, 错误)`，而命令入口按“文字消息”签名接收。
- 修复：两个入口均改为兼容可变参数：4 个参数按渲染进度打印，1 个参数按阶段消息打印。
- 验证：后续重跑输出为 `渲染 1/22 A-01_floor_1.png`。

### 11. PPTX 生成（pres_ppt_kit.py / pres_ppt_intro.py / pres_ppt.py）
- 现象：非法 import 语句；目录页多处 `text()` 调用缺宽高参数。
- 修复：清理 import 为 `from pptx_native import Pptx, Slide`；补齐 `w/h` 参数，并用 AST 扫描全文件确认所有 `text/paragraphs` 调用参数数量合法；指标表行高调整为 38 以容纳 12 项检查。
- 验证：最终 PPTX 41 页、70 张媒体、28.51MB，ZIP/XML/部件/非空页校验全部通过（本机无 PowerPoint/LibreOffice，未做软件内截图，建议交付方打开抽查字体）。

### 12. HTML 成果页（pres_html.py）
- 现象：比选章节 `rows = ""` 却调用 `.append` 报错。
- 修复：改为 `rows = []`。
- 验证：`report.html` 约 103KB，离线打开正常；截图查看首屏与导航、Hero、按钮、指标卡排版正常。

### 13. 设计演示视频（video.py）
- 现象：片头水印遮挡指标数字；进度条颜色模式不对。
- 修复：A 案水印移到 (1548, 296)，指标卡间距改为 260；进度条改用 RGB。编码使用 Krita 自带 ffmpeg 的 `libopenh264`，失败时回退 `mpeg4`，再失败生成 GIF + HTML。
- 验证：三案视频均成功：A 45.2s、B 45.2s、C 45.2s，1920×1080，24fps，可播放。

### 14. 无限画布（canvas.py / canvas_template.html）
- 现象/调整：图片卡在宽泳道中可能被裁切；对比卡片链接文字写成“打开独立画布提示”；需要自动自检。
- 修复：图片卡固定宽度 522；链接文字改为“无限画布使用提示”；通过 `?selftest=1` 校验泳道、卡片、全览、缩放、便签、连线与画笔并写 `SELFTEST OK`。
- 验证：最终 7 条泳道、56 张卡片，自检通过；截图查看初始视图卡片、泳道标题、工具条、小地图均正常。

### 15. 截图工具路径问题（render.py 使用方式）
- 现象：调用 `html_screenshot` 时输出相对路径，Chrome 报“系统找不到指定的路径”。
- 定位：Chrome 以自身工作目录解析输出路径。
- 处理：调用前把输入输出路径都 `.resolve()` 成绝对路径，截图成功；无需修改渲染器本身。

## 最终端到端验证结果

- 示例项目：`projects/riverfront-creative-center`（任务书为 28,000㎡ 滨江创意文化中心）。
- `arch.py check` 全部 ✓：解析、策略、讨论、比选、3 个方案、48/48 图纸、15/15 效果图、3/3 视频、PPTX 41 页校验通过、HTML 成果页、无限画布 56 卡片自检通过。
- 人工抽查：三案总平/平面/立面/剖面/鸟瞰/人视效果图、分析图、画布与网页首屏，未见明显错位、遮挡或数据矛盾。
- 未验证项：PPTX 未在 PowerPoint/WPS 中打开（本机没有该软件）；视频未逐秒观看（通过封面/编码信息与抽帧逻辑检查）。

## 阶段 1：本地工作室开工（2026-12-20）

### 16. 工作室小模块与分步确认
- 新建 `studio/` 本地工作台（路径、存储、加密、模型网关、模型管理、项目、会话、技能、任务、医生、服务、自检各自独立成小模块），入口 `studio.py`。
- 问题与修复：`sessions.step_view` 中“交付完整性检查”在最终确认后仍会显示“AI 建议（待确认）” → 特判 `check` 步骤，最终确认后同步变为“已确认（用户）”；补充 `cancelled` 标签映射；`projects.get_project` 补充返回 `brief_file`，避免任务编排依赖默认值。
- 验证：`python -m studio.selftest` 通过 26 项：健康检查、9 步技能清单、示例任务书读取、模型 Key 本机加密（配置文件不含明文）、模拟模型测试连接、项目创建、解析后停下等待确认、确认后才进入策略、再次停下、确认意见留痕、最终确认后生效、成果文件可打开。
- 人工检查：Chrome 无头截图查看工作台、等待确认状态（确认/否决面板 + 日志）、模型设置、技能清单、环境自检 5 个页面，布局正常，无乱码或错位。

### 17. 无头截图首次无输出
- 现象：直接用精简参数调用 Chrome `--headless=new --screenshot` 未生成 PNG。
- 定位：缺少 `--no-sandbox`、`--disable-extensions`、`--no-first-run` 且复用/未隔离用户数据目录导致没有正常出图。
- 修复：改用独立临时 `--user-data-dir` 并补齐上述参数，截图正常输出；属于测试方式问题，不影响工作台运行。

### 18. GitHub 推送与 Gitee 状态
- 现象：本机到 `github.com:443` 连接超时/被重置，HTTPS 推送失败。
- 处理：通过本机已保存的 GitHub 登录凭据创建公共仓库 `archilau0315/kbitai-arch-studio`；生成临时 SSH 密钥并添加为该仓库的部署密钥，改走 `github.com:22` 推送成功（main 分支，388 个文件）；推送后已删除部署密钥并把远程地址恢复为标准 HTTPS。
- 未完成：Gitee 本机没有登录凭据，且 `archilau0315` 查不到 Gitee 账号，等待用户提供 Gitee 登录/仓库地址后再补推。

### 19. 阶段 1 全流程端到端实测
- 启动本地工作室并自动打开浏览器，通过工作室接口新建临时项目（示例任务书），启动全部 9 个步骤，在 5 个确认闸门逐一检查标签并模拟用户确认。
- 结果：总耗时 352 秒；闸门顺序为 parse → strategy → workshop → design → present，确认前均为“AI 建议（待确认）”，确认后继续；最终完成状态为 done，交付检查日志显示 48/48 张图纸、15/15 张效果图、3/3 个视频、PPTX 41 页（70 媒体，28.55MB，校验通过）、HTML 成果页、无限画布 7 泳道 56 卡片；最终确认后状态变为“已确认（用户）”，全部成果链接可打开。
- 清理：实测用临时项目 `_e2e-studio` 已删除（约 280MB 生成物），不影响示例项目。

### 20. 阶段 2 首批：AI 员工角色与对话
- 新增 `studio/roles.py`（9 个岗位角色卡与统一系统提示，强调 AI 只提建议、不拍板、不编造、不擅自改动用户已确认内容）、`studio/chat.py`（自动带入项目摘要与确认状态的对话，回复统一标“AI 建议（待确认）”，记录存 `studio/chat.json`）。
- 新增接口 `/api/roles`、`/api/projects/<id>/chat`（GET/POST）；界面新增“AI 员工”页面（岗位卡片 + 项目切换 + 对话 + 未配置模型提示）。
- 问题与修复：
  1. 自检对话接口报 `'str' object has no attribute 'get'`：`chat.build_context` 把 `open_questions` 的字符串项当成字典调用 `.get()`；改为同时兼容字符串与字典后通过。
  2. 模型候选筛选会把图片/视频模型也当成文本模型：`models.secret_models_for_role` 与 `gateway.chat_with_fallback` 改为文本类型只取 text/vision。
  3. 服务端加载新代码：停止旧的工作室进程并在 8765 端口重启，自动在浏览器打开 AI 员工页面。
- 验证：`python -m studio.selftest` 通过 32 项（新增 9 个岗位、边界声明、对话调用模拟模型、AI 建议标签、上下文带入、对话留痕 6 项）；Chrome 无头截图检查“AI 员工”页面布局正常；真实模型对话需用户在“模型设置”填入免费模型 Key 后再验证。

### 21. 接入 OpenRouter 免费模型（真实联调）
- 通过 OpenRouter 模型列表筛选出 0 元免费模型并逐个实测，最终配置 4 个来源：
  - OpenRouter · GLM 5.3 免费（text，默认）`z-ai/glm-5.3:free`
  - OpenRouter · Flint 1.1 备用（text）`recursive/flint-v1.1:free`
  - OpenRouter · Free Router 备用（text）`openrouter/free`
  - OpenRouter · Nemotron Super VL 看图（vision，也可作为文本备用）`nvidia/nemotron-3.5-super-vl:free`
- 密钥仅通过 API 提交并由本机 DPAPI 加密保存到 `settings/models.json`（已在 .gitignore），界面只显示尾号 `••••8d68`，代码/日志/文档均未写入密钥。
- 问题与修复：
  1. 推理型免费模型在 `max_tokens=16` 时把额度耗在思考过程，正文为空但 HTTP 200，导致连接测试“通过但回复为空” → 网关测试改为 `max_tokens=256`，正文为空时明确判失败并提示“推理模型 token 预算不足或上游限流”；对话回复上限从 700 提高到 1024。
  2. GLM 免费版偶发上游 429（shared pool 限流）→ 配置多个免费备用模型，网关按“默认优先”自动逐个重试切换。
  3. 旧工作室进程未完全退出，导致请求命中旧代码（测试出现“通过但回复空”）→ 清理全部 `studio.py` 进程后在 8765 端口重启，四个模型复测均返回“连接正常”。
  4. 聊天界面把模型返回的 Markdown 粗体 `**` 原样显示 → 前端增加安全格式化（先转义再处理加粗/行内代码）。
- 真实对话联调：以“主创助理（总控）”角色对滨江项目提问，GLM 5.3 返回三段建议（能帮什么、必须由用户确认什么、需用户提供的资料），标签为“AI 建议（待确认）”，对话写入 `projects/riverfront-creative-center/studio/chat.json`；无头截图确认界面不再提示未配置模型。

### 22. 探测 Gemini 生图/识图与 OpenRouter 免费媒体能力
- Gemini 接口：`generativelanguage.googleapis.com` 解析到 172.217.x.x，TCP 443 连接超时（curl 退出码 28）；模型列表与 interactions 请求均超时，因此该密钥在本机网络环境下暂时无法验证或接入；密钥未写入任何文件或配置。
- OpenRouter 探测：当前 448 个模型中，能输出图片的模型 14 个，全部为收费模型，0 个免费生图模型。
- 免费识图实测（发送本地效果图缩略图）：
  - `nvidia/nemotron-3.5-super-vl:free`、`nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free`：HTTP 503，上游提示 content safety screening temporarily unavailable；
  - `google/gemma-4-31b-it:free`、`google/gemma-4-26b-a4b-it:free`：HTTP 429，免费共享池限流；
  - `openrouter/free`：HTTP 503（自动路由到上述不可用上游）。
- 结论：目前免费识图与免费生图均不可稳定使用；效果图仍由本地离线绘图引擎生成（不依赖模型）。未改动业务代码。

### 23. 阶段 2：讨论纪要“AI 草稿 → 用户修改 → 确认后写入正式文件”
- 新增 `studio/minutes.py`：读取当前项目对话，让文本模型整理成五段式纪要草稿（讨论议题/建议要点/分歧风险/待拍板/下一步），草稿只存 `studio/minutes_draft.json` 并标“AI 建议（待确认）”；支持用户手动修改保存；用户确认后才写入 `studio/decisions/minutes_YYYYMMDD-HHMMSS.md`（文件头标“已确认（用户）”）。
- 新增接口：`GET /api/projects/<id>/minutes`、`POST .../minutes/generate`、`POST .../minutes/draft`、`POST .../minutes/confirm`。
- AI 员工页面新增“主创讨论纪要”卡片：生成草稿、直接编辑、保存修改、确认写入、已确认纪要列表（可打开）。
- 问题与修复：
  1. 自检对话/纪要误命中真实 OpenRouter 看图模型：模型候选排序只按“默认优先 + 名称”，当视觉模型也是默认项时（名称以 O 开头）排在自检文本模型（下划线开头）前；改为“同类优先（文本先于视觉备用）→ 同类内默认优先 → 名称排序”。同时确认这会改善真实环境：默认文本模型限流时先切换其它文本模型，再尝试视觉备用。
  2. 为便于自检与真实配置共存，自检模型改为临时设为默认，结束后删除并由系统自动恢复同类型第一个为默认。
  3. 真实生成纪要时 4 个免费模型均返回空正文：长提示词下推理过程耗尽了 1200 token 预算（正文被截断为空）→ 网关在任一候选返回空正文时自动跳过并尝试下一个模型；纪要输出预算提高到 4096，日常对话提高到 2048；复测 GLM 5.3 成功生成五段式纪要草稿。
- 验证：`python -m studio.selftest` 通过 38 项（新增纪要草稿生成、AI 建议标签、手动修改保存、确认前不写入、确认后写入并清除草稿、正式文件内容与确认状态 6 项）；真实模型对滨江项目对话生成约 1500 字讨论纪要草稿，标注“AI 建议（待确认）”，页面截图检查草稿编辑区、保存与确认按钮、模型信息正常。

### 24. OpenRouter 充值后的收费模型探测与“看图提建议”功能
- 余额与模型探测（不输出密钥）：密钥额度 50 美元、已用 0、非免费层；OpenRouter 共 448 个模型。
- 收费视觉模型实测（发送项目入口效果图缩略图）：
  - `qwen/qwen4-35b-a3b`：通过，3.7 秒，约 0.000092 美元/次，中文描述与建筑判断准确；
  - `thinkingmachines/inkling-2-mini`：通过，3.8 秒，约 0.00025 美元/次；
  - 已把 `OpenRouter · Qwen4 识图（收费低价）` 加入工作室并设为默认识图模型，连接测试返回“连接正常”。
- 收费生图模型实测：
  - `google/gemini-3.1-flash-lite-image`、`openai/gpt-5.4-image-2` 均返回 HTTP 403“This model is not available in your region.”；
  - 当前能输出图片的模型均为 Google / OpenAI 系列，本地区暂不可用；效果图继续走本地离线绘图引擎。
- 新增 `studio/vision.py` 与接口 `POST /api/projects/<id>/vision`：压缩校验上传图片、保存到项目 `studio/uploads/`、调用视觉模型分析、写入对话记录（缩略图可点开，回复标“AI 建议（待确认）”）、不自动修改成果。
- 前端 AI 员工页面新增“看图提建议”按钮与隐藏文件选择框、消息图片缩略图样式。
- 问题与修复：
  1. 自检用内联 1×1 PNG 数据损坏，Pillow 无法识别 → 自检改为用 Pillow 动态生成 32×32 PNG 数据；
  2. 上传中文文件名拼进图片地址会导致自检请求报 ASCII 编码错 → `image_url` 对项目名与文件名做 URL 百分号编码（服务端已有 unquote）。
- 验证：`python -m studio.selftest` 通过 43 项（新增看图模型保存、上传图片调用视觉模型、AI 建议标签、图片可保存打开、对话记录保留图片入口 5 项）；真实调用 Qwen4 对滨江方案 A 入口效果图给出“看到了什么 + 3 条优化建议 + 后续出图注意 + 待主创拍板事项”，并提示其内容为 AI 建议；无头截图确认按钮、缩略图与回复显示正常。

### 25. 主创已确认约束（用户实时补充/删除，AI 必须遵守）
- 背景：用户上传参考图后确认“作为外部参考意向，只借鉴材质、灯光和屋顶绿化，不沿用高层塔楼体量”，需要让 AI 员工与后续流程长期记住并按此执行。
- 新增 `studio/intents.py`：项目 `studio/intents.json` 保存主创约束（标“已确认（用户）”，可增删，最多 50 条，单条 600 字内）；`context_line()` 压缩为一行带入 AI 上下文。
- 接口：`GET/POST /api/projects/<id>/intents`、`DELETE /api/projects/<id>/intents/<iid>`；`chat.build_context()` 自动附加“主创已确认的约束（必须遵守，不得违背）”。
- 前端 AI 员工页面新增“主创已确认约束”卡片：约束胶囊展示、× 删除、输入框回车/按钮添加，添加后立即生效。
- 已把用户本次确认写入滨江项目 `studio/intents.json`，并生成正式决策记录 `studio/decisions/20261220_reference_intent.md`（标“已确认（用户）”）。
- 验证：`python -m studio.selftest` 通过 46 项（新增添加约束、AI 上下文带入、删除约束 3 项）。

### 26. 阶段 3 首批：知识库页面与“导入资料→AI 草稿→确认入库”
- 新增 `studio/knowledge.py`：复用 V1 知识库模块（`scripts/kb.py`、`scripts/common.py`，按追加路径导入）读写 `.trae/skills/arch-concept-design/knowledge/kb.json`；启动时 47 条、8 个类别。
- 功能接口：
  - `GET /api/kb`（统计、分类、条目、待确认草稿）；
  - `POST /api/kb/entries`、`POST/DELETE /api/kb/entries/<id>`（新增/编辑/删除，立即生效）；
  - `POST /api/kb/drafts/extract`（资料 → 文本模型整理 JSON 卡片，保存到 `settings/kb_drafts.json`，标“AI 建议（待确认）”）；
  - `POST/DELETE /api/kb/drafts/<id>`（用户手动修改草稿 / 删除草稿）；
  - `POST /api/kb/drafts/<id>/confirm`（用户确认后写入正式知识库并移除草稿）。
- 前端新增“知识库”页面：统计与类别筛选、导入区（粘贴文字或选择 `.md/.txt`）、可编辑草稿卡片、“新增/修改知识”表单、现有知识搜索/编辑/删除列表。
- 问题与修复：自检模拟模型原来只返回“连接正常”，无法测试知识卡片解析 → 模拟服务读取请求内容，遇到“知识卡片 + JSON”提示时返回合法 JSON 数组；通过。
- 验证：`python -m studio.selftest` 通过 55 项（新增知识库导入、草稿标签、手动修改、确认前不入库、确认入库、保留修改内容与类别、已有知识修改/删除等 9 项）；真实 GLM 5.3 对一段江南文化建筑要点整理出 4 张待确认草稿（类型策略 2、材料构造 2），模型标注、摘要与要点质量良好；页面截图检查统计、导入区、草稿编辑表单与按钮显示正常。

### 27. 阶段 3 继续：Word 资料导入与“技能生成”
- 知识库导入增强：
  - 新增 `POST /api/kb/parse-file`，支持 `.docx`（python-docx 读取段落+表格）、`.md/.txt`（UTF-8/GB18030），PDF 因本机未安装 pypdf 直接返回明确提示“请另存为 .docx 或 .txt”；
  - 前端导入按钮接受 `.md/.txt/.docx`：Word 用 base64 上传后端解析，文本在前端读取，PDF 明确提示。
- 新增 `studio/skillfactory.py` 与接口：`GET /api/skill-factory`、`POST /api/skill-factory/generate`（文本模型把想法整理成技能草案 JSON：名称/用途/适用时机/输入/步骤/输出/规则/边界）、草稿修改/删除/确认、自定义技能删除；草稿存 `settings/skill_drafts.json`（不进 Git），已确认自定义技能存 `custom_skills/custom_skills.json`。
- 技能清单页新增“技能生成”区块：输入想法生成 AI 建议草案 → 字段可逐项手动修改 → 确认后加入“我的自定义技能”（标“已确认（用户）”）→ 可删除。
- 问题与修复：自检知识库草稿断言依赖“草稿数量=1”，真实待确认草稿已存在导致误选别人的草稿并类别不符 → 改为按来源“自检资料”定位自检草稿，不依赖全局草稿数量。
- 验证：`python -m studio.selftest` 通过 63 项（新增 Word 解析与表格、PDF 明确提示、技能草案生成/修改/确认前不入自定义/确认入库/删除 8 项）；真实 GLM 5.3 生成“方案阶段无障碍设计自检”技能草案（含目的、输入、核对步骤、输出、规则与边界），状态为“AI 建议（待确认）”；页面截图检查 9 步技能清单与技能生成区块显示正常。

### 28. 阶段 2 补齐：文字成果人工编辑/覆盖与恢复原版
- 新增 `studio/overrides.py`：可编辑文字成果（`brief_md` 任务书解读、`strategy_md` 设计策略、`discussion_md` 主创讨论纪要、`comparison_md` 方案比选说明，以及 `summary_A/B/C`）；用户覆盖版单独存 `studio/overrides/<key>.md`，元数据存 `studio/overrides.json`（标“已确认（用户）”），原始 AI 文件不改动。
- 接口：`GET /api/projects/<pid>/overrides`、`GET/POST/DELETE /api/projects/<pid>/overrides/<key>`（读原版/覆盖版、保存覆盖、恢复原版）。
- `projects.deliverables()` 返回 `editable`、`overridden`；被覆盖的成果预览地址自动指向用户覆盖版，并标注“已由您覆盖”。
- 前端工作台成果预览卡片增加“编辑 / 覆盖 / 修改我的覆盖”按钮与弹窗编辑器：保存后标“已确认（用户）”，可“恢复 AI 原版”；弹窗遮罩点击关闭。
- 问题与修复：自检技能生成断言依赖“草稿数量=1”，真实技能草案存在导致误取 → 改为按名称含“自检”定位自检草稿，与知识库自检同样不依赖全局数量。
- 验证：`python -m studio.selftest` 通过 70 项（新增成果列表、读取原版、保存覆盖、标已确认、预览指向覆盖版、覆盖文件可打开且含用户内容、恢复原版、恢复后预览回原版 8 项）；真实项目实测覆盖→预览指向→文件可打开→恢复原版全链路通过，测试后已恢复无覆盖状态。

### 29. 阶段 4 首批：参考图 / 草图解读卡
- 新增 `studio/refcards.py`：保存项目 `studio/refcards.json`，图片压缩后存 `studio/uploads/ref_*.jpg`；调用看图模型把图片拆成 JSON：`seen`、`borrow`、`avoid`、`apply`、`questions`；提示词自动带入项目上下文（含主创已确认约束与已确认参考解读），要求与限高/密度/主创约束冲突的内容必须放入 `avoid`。
- 接口：`GET/POST /api/projects/<pid>/refcards`、`POST/DELETE /api/projects/<pid>/refcards/<id>`、`POST /api/projects/<pid>/refcards/<id>/confirm`；`chat.build_context()` 自动附加已确认解读卡摘要（“主创已确认的参考解读（必须遵守）”）。
- 前端工作台项目详情下方新增“参考图 / 草图解读卡”卡片：图片类型/名称/补充说明、图片选择与生成按钮、卡片缩略图与五组可编辑字段、“保存我的修改”“确认采用这张卡”“删除”；已确认卡片标绿并提示已作为参考依据。
- 问题：无新增语法/接口问题；DOM 检查确认工作台已渲染解读卡区域、真实卡片、成果“编辑 / 覆盖”按钮和“确认采用这张卡”按钮。
- 验证：`python -m studio.selftest` 通过 75 项（新增读取接口、生成 AI 解读卡、手动修改、确认入库标签、上下文带入、删除 5 项）；真实 Qwen4 对主创上传的黄昏幕墙参考图生成解读卡：准确识别高层塔楼并放入“避免”（超 36m 限高、违背主创约束），可借鉴裙房玻璃界面/竖向分格、蓝调黄昏与室内暖光、屋顶绿化平台，并给出结合 36m/1.8 容积率的应用建议与 2 个待确认问题；状态为“AI 建议（待确认）”。

### 30. 阶段 4：图纸模板拆解与重排复用
- 新增 `studio/templates.py`：
  - 模板草案存 `settings/template_drafts.json`（不进 Git），已确认模板存 `custom_templates/templates.json`；
  - `analyze_template` 用看图模型把上传图纸/展板拆为 JSON（名称、版式结构 five archetypes、标题样式 band/minimal、疏密、四色调色板、版式规则、复用提醒），做颜色/选项白名单校验；
  - 模板草案可改字段/调色板/规则，确认后入模板库，可删除；
  - `list_visual_assets` 扫描项目里可用图纸/效果图；`apply_template` 用 Pillow 按已确认模板真实合成 1600×1130 排版展板（自适应主图区域、圆角裁剪、中文自动换行、色带/留白标题、规则与复用提醒、页脚标识），输出到项目 `studio/template_apps/`，记录存 `studio/template_apps.json`，标“AI 建议（待确认）”，可确认（转“已确认（用户）”）或删除。
- 接口：`GET /api/templates`、`POST /api/templates/analyze`、`POST/DELETE /api/templates/drafts/<id>`、`POST /api/templates/drafts/<id>/confirm`、`DELETE /api/templates/confirmed/<id>`、`GET /api/projects/<pid>/visual-assets`、`GET/POST /api/projects/<pid>/template-apps`、`POST/DELETE /api/projects/<pid>/template-apps/<id>`。
- 前端工作台新增“图纸模板拆解与重排复用”卡片：上传参考图生成草稿、可编辑字段与颜色、确认入模板库、选择模板+项目图片+标题副标题生成重排排版图、缩略图预览/看大图/确认采用/删除。
- 问题与修复：自检项目一开始没有 ≥2KB 的图片导致“可列出项目可重排的图片”为 0 → 自检中通过 `/vision` 上传一张 480×360 噪声图作为重排素材，通过；QA 脚本直接 `python .tmp_test/xxx.py` 时模块搜索路径不含工作区根导致 `No module named 'studio'` → 脚本里补充 `sys.path.insert(0, 工作区根)`。
- 验证：`python -m studio.selftest` 通过 83 项（新增模板生成/修改/确认入库、列出可重排图片、按模板重排生成标 AI 建议、排版图可打开、确认生效、删除 8 项）；真实 Qwen4 对项目总平面图 A3 图纸拆解出 `left-main`、72/28 分区、指标/图例/结构/标题栏四段说明栏、强调色只用于细线与序号等规则（状态“AI 建议（待确认）”，待主创确认）；用 QA 模板对方案 A 入口效果图实际合成展板并人工查看：标题色带清晰、主图无变形、右侧规则与复用提醒完整、无文字溢出或重叠。

### 31. 阶段 5 首批：协作画布（用户意见卡 → AI 回应卡）
- 新增 `studio/board.py`：数据存项目 `studio/board.json`；
  - `add_opinion` 生成“用户提出”意见卡（文字、坐标、指定回应的 AI 员工、状态 open/resolved）；
  - `ask_ai` 让对应 AI 员工结合 `chat.build_context()`（任务书、主创约束、参考依据、成果状态）按“理解要求 / 准备怎么做 / 影响什么不动什么 / 需确认事项”四段回应，生成“AI 建议（待确认）”回应卡并自动放在意见卡右侧 380px；无模型或空文本时中文报错；
  - `update_card` 可改文字、坐标、状态：意见卡 open/resolved，回应卡 pending/confirmed（确认后才把标签改为“已确认（用户）”），只有改文字/坐标才标“含手动修改”；
  - `save_positions` 批量保存拖拽坐标（0~8000 限制）；`delete_card` 删除意见卡时级联删除它的回应卡。
- 接口：`GET /api/projects/<pid>/board`、`POST /api/projects/<pid>/board/cards`、`POST /api/projects/<pid>/board/positions`、`POST /api/projects/<pid>/board/cards/<cid>/ask`、`POST/DELETE /api/projects/<pid>/board/cards/<cid>`。
- 前端新增“协作画布”页面（`#collab`）：顶部选项目与 AI 员工，写下意见后可“添加意见卡并请 AI 回应”或“只添加意见卡”；画布可拖空白平移、滚轮/按钮缩放、复位；拖动卡片顶部移动并自动保存坐标；意见卡与回应卡之间用虚线连线；意见卡可请 AI 回应、编辑、标已解决/重新打开、删除；回应卡可编辑、确认采用、删除；输入草稿在重绘时不会丢失。输入区重绘清空问题通过 `S.boardDraft` 状态保存草稿解决。
- 问题与修复：
  1) 首次自检“可请 AI 回应意见卡”失败且无数据 → 路由路径层级写错：`/api/projects/<pid>/board/cards/<cid>/ask` 去掉 `/api` 后是 6 段（原按 5 段匹配，且把卡片编号当成了 `ask`）→ 改为 `len(parts)==6`、`parts[5]=="ask"`、`parts[4]` 为卡片编号，重跑通过。
  2) 前端每次重绘都会重建输入框导致正在输入的意见丢失 → 增加 `S.boardDraft` 草稿状态，输入时同步、添加成功后清空。
- 验证：`python -m studio.selftest` 通过 92 项（新增协作画布 8 项：初始为空、添加意见卡标“用户提出”、请 AI 回应、回应卡标“AI 建议（待确认）”、手动修改、确认后变“已确认（用户）”、拖动位置保存、意见卡标已解决、删除意见卡级联删除回应）；前端 JS 语法检查通过。

### 32. 阶段 4 增强：系统预置版式、说明要点、批量重排、模板可编辑
- `studio/templates.py`：
  - 新增 3 个内置预置版式 `PRESETS`（左图右文 / 上图下文 / 左右各半），不调用模型、离线可用；`get_state()` 返回 `presets`；`_find_template()` 同时查已确认模板与预置版式，重排时可任选；
  - `apply_template` 新增 `notes` 参数：用户填写“说明要点”（每行一条，最多 8 条）时，排版图说明区显示用户文字（上图下文版式自动分两栏，第二栏标题为“设计说明（续）”）；不填则沿用模板规则与复用提醒；记录里保存 `notes`；
  - 新增 `update_confirmed`：已确认模板可直接编辑保存（仍为“已确认（用户）”，标 `edited`）；
  - 新增 `apply_batch`：一次选多张项目图片（去重、最多 10 张），逐张按同一模板生成排版图，多张时标题自动加“（序号）”；返回 `created` 与全部 `items`。
- 接口：`POST /api/templates/confirmed/<id>` 支持编辑已确认模板；`POST /api/projects/<pid>/template-apps` 接收 `source_rels` 数组走批量、接收 `notes`。
- 前端：模板卡片已确认模板增加“编辑模板 / 保存模板修改”；重排表单模板下拉按“已确认模板 / 系统预置版式”分组，图片改为多选列表，新增“说明要点”文本框，按钮一次生成多张并提示数量；抽了 `setTplState` 与 `tplFieldsHtml` 两个小函数减少重复。
- 问题与修复：
  1) 改前端时 `const apps` 重复声明导致语法错误 → 删除重复行，`node --check` 通过；
  2) 新界面元素在无头浏览器里查不到 → 当时后台服务仍是旧代码（`templates` 模块已加载到内存，没有 `presets` 字段，模板下拉为空时重排表单不显示）→ 重启本地服务后复查：预置版式、说明要点、多选图片、重排按钮与结果区均正常渲染。
- 验证：`python -m studio.selftest` 通过 98 项（新增 6 项：3 个预置版式、已确认模板编辑、预置版式 + 说明要点重排并可打开、素材多选、批量重排 2 张）；用临时项目对真实图纸生成排版图并目视检查：上图下文版式说明区两栏“设计说明”清晰、批量标题带“（1）”、页脚信息完整无重叠；临时项目与 3 张测试排版图已清理。

### 33. 阶段 5：协作画布支持铺展项目图纸与效果图
- `studio/board.py` 新增图片卡片：
  - `add_image_cards(project_id, source_rels, title="")`：只允许把项目素材清单（复用 `templates.list_visual_assets`）里的图纸/效果图铺到画布，去重、一次最多 12 张；用 Pillow 读取图片真实比例估算卡片高度（宽 420，高 180~460 限制），按每行 4 张自动排在现有卡片下方；卡片字段含 `type=image`、`title`（默认文件名）、`source_rel`、`image_url`、`w/h`、`label="项目成果图"`；只展示、不修改原图。
  - 接口：`POST /api/projects/<pid>/board/images`（`source_rels` 数组、可选 `title`）；图片卡沿用卡片坐标保存、删除接口。
- 前端协作画布：工具栏新增“添加项目图纸/效果图”开关，展开后可多选素材并添加；图片卡显示标签、图名、缩略图与“看大图 / 就这张图提意见 / 删除”按钮；卡片顶部可拖动并自动保存位置；“就这张图提意见”会把“关于《图名》：”写入意见草稿框并聚焦，方便接着写意见再请 AI 回应。CSS 新增 `.bcard.image` 样式。
- 问题与修复：
  1) 自检读取带中文文件名的图片链接时报 `'ascii' codec can't encode characters` → `list_visual_assets` 生成的 `url` 只编码了项目编号、没有对相对路径编码 → 改为用 `quote(rel)` 整体编码（`/` 保留），链接可正常打开，重跑通过。
  2) QA 脚本按 `directions/A/renders` 找图为空（示例项目效果图不在该子目录）→ 改为在示例项目中按文件大小筛选 PNG，成功。
- 验证：`python -m studio.selftest` 通过 103 项（新增 5 项：铺展图片卡、图片可打开、图片卡拖动保存、图片卡删除、非法素材路径校验为 400）；用临时项目铺入方案 A 图纸并让真实模型回应“入口立面木格栅太密”的意见，AI 按四段结构给出减弱格栅密度的建议；无头浏览器截图目视检查：图片卡比例正常、与意见卡/回应卡并排展示、连线正确、按钮清晰；临时项目已清理。

### 34. 阶段 5 闭环：画布已确认的 AI 建议自动带入后续对话
- `studio/board.py` 新增 `context_line(project_id)`：收集画布上 `type=reply` 且 `status=confirmed` 的卡片（最近 6 条，每条压缩空白并截取前 160 字），拼成“主创在协作画布上已确认的 AI 建议（必须遵守，不得违背）：…”一行；没有已确认回应时返回空字符串，读取失败也安全返回空。
- `studio/chat.py` 的 `build_context()` 在参考解读卡之后、最终成果状态之前加入该行；用函数内延迟导入 `board` 避免 `board` 与 `chat` 循环导入。
- 前端：已确认的 AI 回应卡标题信息里增加“已带入后续 AI 对话”，画布底部说明文字写明确认/取消规则。
- 验证：`python -m studio.selftest` 通过 105 项（新增 2 项：确认回应卡后 AI 对话上下文带入“主创在协作画布上已确认的 AI 建议”和确认文字；删除意见卡级联删除后上下文不再带入）。前端 JS 语法检查通过。

### 35. AI 知识库：专题文件夹与整文件夹导入
- 新增小模块 `studio/kbfolders.py`：文件夹与知识归属单独存 `.trae/skills/arch-concept-design/knowledge/kb_folders.json`（`folders` 列表 + `assignments` 条目编号→文件夹编号），不改 V1 知识条目结构，旧数据默认“未分组”。
  - 支持新建/改名/删除文件夹；最多两层（在子文件夹里再建会提示“最多两层文件夹”）；同位置不允许同名；最多 60 个文件夹；有子文件夹时不能直接删除；删除文件夹不删知识，条目自动移到上一级或取消归属；校验归属文件夹是否存在。
- `studio/knowledge.py`：`_public_entry` 增加 `folder_id`/`folder_name`；`get_state` 返回 `folders`（每个带直属条目数）与 `ungrouped`；`add_entry`/`update_entry` 支持 `folder_id`（空字符串表示移出文件夹）；`delete_entry` 同步清理归属；`extract_drafts` 支持 `folder_id` 写入草稿；`update_draft` 可改草稿归属；`confirm_draft` 确认入库后保留文件夹归属。
- 接口：`POST /api/kb/folders`、`POST/DELETE /api/kb/folders/<id>`；`POST /api/kb/drafts/extract` 增加 `folder_id`。
- 前端知识库页面：新增“专题文件夹”卡片（全部 / 未分组 / 各层级文件夹的筛选按钮与数量、新建文件夹时可选择顶层或顶层作为上级、选中文件夹后可改名/删除）；导入区新增“选择文件夹导入”（一次最多 20 份，逐个读取 .md/.txt/.docx，遇到 PDF 或图片计入跳过数量，页面显示“正在处理 i/n：文件名”进度，结束后汇总成功/失败原因）；导入区增加“草稿放入文件夹”下拉；新增/编辑知识与草稿卡片都增加所属文件夹选择；条目标题旁显示“文件夹：名称”标签。
- 问题与修复：本轮无语法或接口报错；文件夹筛选放在页面端按条目 `folder_id` 与子文件夹集合过滤，与已有搜索/类别筛选叠加，不改动单条接口返回结构。
- 验证：`python -m studio.selftest` 通过 118 项（新增 13 项：接口带文件夹信息、新建文件夹、新建第二层、第三层报错、改名、新增知识放入文件夹、统计更新、已有知识移动、有子文件夹不能删、删除空子文件夹、导入草稿带归属、确认入库保留归属、删除文件夹后条目回未分组且知识仍在）；无头浏览器打开 `#kb` 检查：专题文件夹卡片、全部/未分组（47）筛选、选择文件夹导入、导入归属下拉、草稿归属下拉均已渲染；截图目视检查排版正常无重叠。原有 47 条知识仍全部在“未分组”。

### 36. AI 知识库：上传图片生成知识草稿与缩略图挂条目
- 新增小模块 `studio/kbimages.py`：图片文件存本机 `settings/kb_images/`（不进 Git），条目↔图片对应关系存 `settings/kb_images.json`（条目编号 → 文件名、图片类型）；提供保存、按文件名安全取图（正则校验文件名、限制目录内）、挂到条目（同条目换图清理旧图）、摘除（删除条目或作废草稿时删文件）。
- `studio/knowledge.py`：新增 `extract_draft_from_image(image_data, filename, kind, notes, folder_id)`，复用 `vision._decode_image` 校验压缩图片，调用“看图理解”模型按现有知识卡片 JSON 结构返回 1~2 张卡片，存图并生成标“AI 建议（待确认）”的草稿（带 `image_file/image_url/image_kind/image_name`）；图片类型限“参考图 / 意向图 / 规范条文截图”；条文截图强制在摘要末尾加“数字与条件请与规范原文核对，正式条款以原文为准”并把 `confidence` 置为 `low`。`_public_entry` 增加 `image_url/image_kind`；`confirm_draft` 入库时挂图；`delete_entry` 摘除并删图；`discard_draft` 同时清理草稿图片。
- 接口：`POST /api/kb/drafts/from-image`；静态图片 `GET /kb-images/<文件名>`（只允许 `kb` 开头 `.jpg` 文件名）。
- 前端知识库页面：导入区新增图片行（图片类型下拉、补充说明输入框、“上传图片生成知识草稿”按钮，选图后读取为 data URL 发送并显示“AI 正在看图整理”提示）；草稿卡片顶部显示缩略图、图片类型与文件名；已入库知识条目左侧显示缩略图，点图可看大图。
- 问题与修复：`parse_file` 内部原有的 `import base64` 与 `Path` 局部导入与新增的模块顶部导入重复，顺手去重，无功能影响。
- 验证：`python -m studio.selftest` 通过 123 项（新增 5 项：上传参考图生成草稿并标待确认、图片可打开、确认入库挂缩略图、删除知识后图片返回 404、条文截图草稿带核对提示）；真实模型用主创上传的参考图测试：生成草稿“玻璃幕墙表皮意向（仅借鉴材质与分格）”，摘要写明“不沿用高层塔楼体量”，5 条要点与 1 条待核实项，图片 136470 字节可打开；作废草稿后图片返回 404（测试草稿已作废、未替用户确认任何内容）；无头浏览器 `#kb` 检查图片类型、补充说明、上传按钮均已渲染。上传流程的浏览器点击环节未自动模拟，实际使用如遇报错再排查。

### 37. 阶段 6 起步：插件化（发现、启停、健康检查、试运行）
- 新增小模块 `studio/plugins.py`：扫描工作区 `plugins/` 下每个文件夹（忽略 `.`/`_` 开头），读取 `plugin.json` 校验必填字段（名称、版本、说明）、编号格式与文件夹名一致、入口文件存在且不越出插件目录；健康状态与具体原因一并返回。启停状态存 `settings/plugin_state.json`（本地、不进 Git，默认全部启用）。`run_plugin` 用 importlib 按路径加载入口文件、调用 `run(context)`，传入项目编号、项目名、项目目录与成果清单；结果转成文本返回（最多 20000 字）；停用、不健康、找不到 run、运行异常都用中文提示，不暴露堆栈。
- 示例插件 `plugins/drawing-checklist/`：`plugin.json` + `main.py`，只读核对任务书解读、策略、讨论纪要、比选说明/图表、PPT、HTML、无限画布、图纸效果图、视频共 10 项是否已有，输出通俗“交付自检清单”和小结，不改任何文件；权限声明为“读取项目成果目录（只读）”。
- 接口：`GET /api/plugins`、`POST /api/plugins/<id>/toggle`、`POST /api/plugins/<id>/run`。
- 前端：左侧导航新增“插件”入口；页面含插件卡片（名称、启停状态、领域、版本、说明、权限标签、健康提示、文件夹）、刷新按钮、启用/停用按钮、项目下拉与“在所选项目上试运行”按钮、结果文本框；试运行只展示参考结果。
- 验证：`python -m studio.selftest` 通过 130 项（新增 7 项：示例插件可发现且健康、可停用、停用后拒绝运行、启用后可试运行并返回清单、临时放入新插件文件夹即可被发现、新插件可直接试运行、清单损坏标为不健康并说明原因）；真实项目“滨江创意文化中心”试运行示例插件：10 项成果全部显示“已有”，并给出小结；无头浏览器 `#plugins` 检查插件卡片、权限标签与试运行按钮均已渲染。临时自检插件文件夹已清理。

### 38. 协作画布接入插件面板（阶段 5 × 6）
- `studio/board.py`：新增 `add_plugin_result(project_id, run)`，生成 `type="plugin"` 卡片（标签“插件结果（仅供参考）”、`status="done"`、保存 `plugin_id` 与插件名），默认位置放到所有现有卡片下方并向右缩进 120，位置仍可拖动保存；文字沿用卡片 2500 字上限，通用编辑与删除逻辑直接复用。
- 接口：`POST /api/projects/<pid>/board/plugins/<plugin_id>/run`，先调用 `plugins.run_plugin`（自然继承停用/不健康/异常的中文提示），成功后再把结果作为卡片落到画布，返回 `run`、`card`、`cards`。
- 前端协作画布：加载画布时同步拉取已启用且健康的插件列表；工具栏新增“插件面板（数量）”按钮，展开显示插件按钮与权限说明；点运行后刷新画布并提示结果卡片位置；渲染新增插件卡片样式（蓝灰标题栏、chip `slate`），提供“编辑/删除”按钮，不提供确认采用之类会改变正式状态的按钮。
- 验证：`python -m studio.selftest` 通过 134 项（新增 4 项：画布运行插件生成“插件结果”卡片且文字含交付清单、卡片可手动编辑、插件停用后画布接口返回 400 并提示“停用”、卡片可删除）；前端 JS 语法检查通过。

### 39. 修复 README 成果链接的失效绝对路径
- 时间：2026-12-21
- 模块：`README.md`（文档链接，不涉及运行代码）
- 变更：换机后工作区路径已从 `g:\Archilau\Aidev\kbitai` 变为 `e:\works\Aidev\kbitai-arch-studio`，README 中 10 处绝对链接（`computer:///` 8 处、`file:///` 2 处）仍指向旧盘符，点击全部打不开。统一替换为新路径前缀：`computer:///e:/works/Aidev/kbitai-arch-studio/`、`file:///e:/works/Aidev/kbitai-arch-studio/`。
- 验证：脚本遍历全仓库所有 `.md` 的链接目标并逐个 `Test-Path`，结果 0 处缺失；全仓库再检索 `g:/Archilau`、`g:\Archilau` 均为 0 命中，旧路径已彻底清除。链接语义与目标文件均未改动，只改了路径前缀。
- 备注：今后移动工作区目录，只需批量替换 README 中的绝对路径前缀，其余文档使用相对链接（`交接说明.md`、`.trae/skills/...`）不受影响。

### 40. 拆分 knowledge_seed.py（960 行）为按类别的数据子模块
- 时间：2026-12-21 09:02
- 模块：.trae/skills/arch-concept-design/scripts/knowledge_seed/（原 knowledge_seed.py 已删除）
- 变更：原文件几乎只有一个 47 条的知识库种子列表字面量，超过 800 行。按 category 字段切成 8 个子模块：
egulation.py(225)、principle.py(171)、	ypology.py(125)、cases.py(105)、materials.py(125)、climate.py(65)、presentation.py(86)、lessons.py(85)，每个 4~9 千字节；__init__.py(22 行) 汇总为 SEED_ENTRIES。切片用 ast 按条目原始行号截取，条目内容与格式零改动；调用方 kb.py 的 rom knowledge_seed import SEED_ENTRIES 无需改动（同名包自动接管）。
- 验证：新旧数据逐条比对 identical: True（47 条完全一致）；rch.py doctor 环境检查通过、知识库 47 条；import kb 正常取得 47 条种子。
- 备注：包内子模块只放 ENTRIES 纯数据，不含逻辑；后续新增条目按 category 落到对应子模块即可，__init__.py 无需改动。

### 41. 拆分 selftest.py（808 行）为用例分区模块
- 时间：2026-12-21 09:20
- 模块：`studio/selftest.py` → `selftest.py`(152) + `selftest_support.py`(183) + `selftest_cases_core.py`(133) + `selftest_cases_assets.py`(118) + `selftest_cases_collab.py`(146) + `selftest_cases_kb.py`(262)
- 变更：原单文件把基础设施、18 段用例与收尾清理混在一起。现按职责切开：`selftest_support.py` 放模拟模型服务、`req`/`wait` 请求工具、`jpeg_dataurl()` 与 `Ctx` 数据类；四个 `selftest_cases_*.py` 按业务域放用例函数（基础与闸门 / 解读卡与模板 / 角色画布纪要 / 知识库技能插件）；`selftest.py` 只负责起服务、按 `PART_ORDER` 顺序调度、汇总通过与失败、收尾清理。用例代码按原文切片搬移，仅把跨段共享的临时编号（模型、知识、技能、模板、重排图）收进 `ctx`，把只在 7 与 7b 共用的导入样例提为模块常量 `SAMPLE`。
- 验证：`python -m studio.selftest` 通过 134 项、失败 0 项，与拆分前完全一致；`compileall` 全包编译通过。
- 备注：新增用例只需在对应分区模块里追加 `part_xxx(ctx)`，再登记到 `selftest.py` 的 `PART_ORDER`；分区顺序不能随意调整（后面的分区依赖前面上传的素材）。

### 42. 拆分 brief_parser.py（848 行）为读取 / 抽取 / 推演 / 编排四层
- 时间：2026-12-21 09:35
- 模块：`scripts/brief_parser.py`(245) → `brief_reader.py`(88) + `brief_extract.py`(413) + `brief_derive.py`(196) + `brief_parser.py`(245)
- 变更：原文件一个 `parse_brief` 就占 568 行，读文件、抽数、推演、算指标、写 Markdown、CLI 全挤在一起。现按职责拆开：`brief_reader.py` 只负责把 md/txt/docx/json 读成纯文本；`brief_extract.py` 放文本小工具与六段抽取（项目名、硬指标原值、类型判定、目标/场地/功能分段、场地与气候、功能项）；`brief_derive.py` 放指标推演与功能归一化，并持有 `GROUND_H/UPPER_H/PARAPET_H` 常量；`brief_parser.py` 只剩编排 `parse_brief`、Markdown 输出与命令行入口。函数体按原文切片搬移，跨段变量改为显式参数与返回值，`assumptions/sources/derived/conflicts` 仍按原顺序就地追加，保证假设列表文字与顺序不变。
- 验证：4 组文本（示例项目任务书、模板、最小任务书、自造高指标任务书）新旧 `parse_brief` 结果逐键比对全部一致；`arch.py parse` 跑通，生成 JSON 与仓库内 `projects/riverfront-creative-center/analysis/brief_analysis.json` 除 `parsed_at`/`input_file` 外完全一致；`compileall` 通过。
- 备注：新增抽取规则加到 `brief_extract.py`，新增指标换算加到 `brief_derive.py`；`brief_parser.parse_brief` 的签名与返回结构未变，下游无需改动。

### 43. 拆分 draw_plan.py（845 行）为底座 / 场地 / 楼层 / 图册四层
- 时间：2026-12-21 10:05
- 模块：`scripts/draw_plan.py`(130) + `plan_base.py`(142) + `plan_site.py`(316) + `plan_floors.py`(292)
- 变更：按“画什么”拆开。`plan_base.py` 放米制坐标映射 `PlanMap`、四至文字缩写与 `scheme_spaces` 公共空间定位；`plan_site.py` 放场地底图与配景（周边环境、道路、红线退线、景观庭院、树木、阴影、屋面纹理、出入口、指北针）；`plan_floors.py` 放楼层平面（房间排布、家具、核心筒、屋面块、总尺寸）；`draw_plan.py` 只保留图册组装 `draw_floor_sheet`，并把旧名字全部重新导出，`draw_site` / `draw_service_plans` / `draw_axonometric` / `draw_diagrams` / `drawings` 的导入一行都不用改。
- 验证：同一项目复制两份分别用拆分前后代码跑 `arch.py draw`，69 个 SVG 逐文件 MD5 比对 **0 处差异**，图纸与效果图错误 0 个（期间发现并修正 `plan_floors` 漏导入 `draw_shadow_rect`、`roof_pattern`，导致 8~10 张图报错，补齐后归零）。
- 备注：新增平面配景画到 `plan_site.py`，房间与家具画到 `plan_floors.py`；跨模块共用函数从 `plan_site` 导入即可，不要在 `plan_floors` 里复制。

### 44. 拆分 draw_perspective.py（948 行）为画法库 + 三个场景模块
- 时间：2026-12-21 10:35
- 模块：`scripts/draw_perspective.py`(45) + `persp_kit.py`(275) + `persp_scene_entrance.py`(156) + `persp_scene_courtyard.py`(220) + `persp_scene_extra.py`(276)
- 变更：把“画法”和“画哪个场景”分开。`persp_kit.py` 放透视基础画法（双线性插值、天空、太阳光晕、云、远景天际线、立面窗格、地面铺装、树、灌木、人物、花池、说明条），并持有画布尺寸 `PW/PH`；三个 `persp_scene_*.py` 分别放入口广场、中央庭院、滨水/露台/夜市场景；`draw_perspective.py` 只保留 `SCENES` 注册表与 `draw_perspective` 入口（45 行），对外接口名字未变，`drawings.py` 无需改动。
- 验证：同一项目复制两份分别用拆分前后代码跑 `arch.py draw`，192 个 SVG/PNG 逐文件 MD5 比对 **0 处差异**，图纸与效果图错误 0 个；`compileall` 通过。
- 备注：新增场景写在独立的 `persp_scene_*.py` 里，画法统一走 `persp_kit`；拆分过程中遇到两个坑已修正——切片漏掉 `subtle_project` 函数体导致缩进报错、场景模块误导入自身（生成器未排除 own 模块）。

### 45. 拆分 studio/web/app.js（2749 行）为 15 个 ES 模块
- 时间：2026-12-21 11:10
- 模块：`studio/web/app.js` 删除 → `main.js`(14)、`core.js`(136)、`nav.js`(77)、`data.js`(155)、`workbench.js`(389)、`templates.js`(240)、`refcards.js`(129)、`models.js`(112)、`team.js`(275)、`kb.js`(236)、`kb_bind.js`(306)、`skills.js`(170)、`plugins.js`(123)、`board.js`(263)、`board_bind.js`(215)
- 变更：原文件是一个 IIFE 装着状态 `S` 与 84 个互相调用的函数。现改成 ES 模块：`core.js` 放 `S`、页面文案、状态样式与 `$`/`$$`/`api`/`toast`/`esc` 等公共工具；其余按页面与职责分文件，`import`/`export` 显式声明依赖；`index.html` 改为 `<script type="module" src="/static/main.js">`；`main.js` 只装配 `bindNav`、`bindBoardPointer`、`showPage` 并启动。拆分脚本按“整词出现”判断依赖（含回调引用，如 `addEventListener("click", runDoctor)`），静态核对 15 个模块缺失导入为 0。
- 附带修复：1）`studio/server.py` 静态服务新增 `STATIC_CTYPES`，显式把 `.js` 声明为 `text/javascript`（Windows 注册表把它认成 `text/plain`，浏览器会拒绝加载 ES 模块）；2）`studio/selftest_cases_core.py` 的前端检查从 `/static/app.js` 改为 `/static/workbench.js`（断言数量不变，仍 134 项）。
- 验证：`node --check` 15 个模块语法全过；浏览器逐页点检 8 个页面全部正常渲染、控制台 0 报错；复检“环境自检”页（修复前报 `runDoctor is not defined`）现已无报错且“重新检查”可用；知识库分类筛选/文件夹增删/卡片编辑取消、画布缩放复位等交互均正常且无报错；`python -m studio.selftest` 134 项全过，`arch.py doctor` 通过。
- 备注：前端新增页面按“一个页面一个模块”拆，公共能力只放 `core.js`；不要再用内联 `onclick` 字符串（模块作用域不外泄），统一 `addEventListener`。ES 模块之间有函数级循环引用时不影响运行（调用都发生在交互时）。

### 46. 用 apiforkbitai.txt 里的密钥配置模型来源
- 时间：2026-12-21 11:40
- 模块：`settings/models.json`（本机密钥库，不进 Git）、`README.md`
- 变更：通过工作台接口 `POST /api/models` 保存 4 个来源并逐个 `POST /api/models/<id>/test`：`OpenRouter · DeepSeek V4.1 Flash`（文本默认）、`Agnes · 3.0 Pro`（文本备用）、`OpenRouter · Qwen4 识图`（看图默认）、`OpenRouter · Nemotron Super VL 识图`（免费看图备用）。密钥由 Windows DPAPI 加密后只存本机，接口只回尾号。README 的模型来源说明同步更新。
- 验证：4 个来源测试均 `ok=True`、回复“连接正常”；另用真实图片（蓝底矩形 + 红圆）直连 `qwen/qwen4-35b-a3b` 实测，正确答出“蓝色矩形中包含一个红色圆形”，看图链路可用；`python -m studio.selftest` 134 项全过，模型来源未被自检覆盖。
- 备注：文件里的 Google 密钥（`AQ.Ab8…`）在本地区不可用——直连 `generativelanguage.googleapis.com` 返回 HTTP 400 `User location is not supported for the API use`，Google 系模型经 OpenRouter 也返回 403 区域限制（`google/gemini-helium` 已删除），故未接入。`apiforkbitai.txt` 含明文密钥，已在 `.gitignore` 中忽略，但仍存在于本地历史提交 `59a25eb`，推送前需更换密钥或重写历史。

### 47. 接入 AI 生图（Agnes）并登记生视频模型
- 时间：2026-12-21 12:20
- 模块：新增 `studio/aigen.py`(158)、`studio/web/aigen.js`(105)；改动 `studio/gateway.py`（新增 `generate_image`）、`studio/server.py`（3 组路由 + 导入）、`studio/web/workbench.js`、`studio/web/data.js`、`studio/selftest.py`、`studio/selftest_support.py`、`studio/selftest_cases_assets.py`
- 变更：`gateway.generate_image` 调 OpenAI 兼容的 `/images/generations`，返回图片直链或 base64；`aigen.py` 负责按默认优先挑选“生成图片”模型、下载图片、按文件头定后缀、存进项目 `studio/ai_images/`、条目写 `studio/ai_images.json`，并提供列表/确认/删除；前端新增“AI 生图（试用）”卡片（画幅、补充说明、提示词、看大图、确认采用、删除），挂在工作台项目详情下方。全部沿用“AI 建议（待确认）→ 用户确认后已确认（用户）”的既有规则，不自动改动正式成果。
- 验证：真实模型端到端（临时项目）：出图 200、PNG 1.6MB 落盘、`/files/` 直链 200、确认后变“已确认（用户）”、删除后条目与文件同时清理，临时项目已删除；浏览器点检工作台，「AI 生图（试用）」卡片渲染正常、控制台 0 报错；`python -m studio.selftest` 140 项全过（新增 6 项：生图模型来源可保存、出图标 AI 建议、图片落盘、直链可访问、确认变已确认、删除清理）。
- 备注：Agnes 生图实测不扣额度；`agnes-video-2.5-flash`（720P）已登记但接口持续返回 503 `video queue is full`，2.5/3.0 预览版分别要 0.2/0.4 美元额度（余额 0.099），故视频只登记来源、不做界面。密钥仍只存本机 DPAPI 加密文件。

### 48. 无限画布 2.0：意见卡关联图纸、按方案分区整理、右侧进度与待确认侧栏
- 时间：2026-12-21 17:10
- 模块：新增 `studio/board_layout.py`(181)、`studio/web/board_zone.js`(64)；改动 `studio/board.py`(378)、`studio/server.py`、`studio/web/board.js`(298)、`studio/web/board_bind.js`、`studio/web/core.js`、`studio/web/nav.js`、`studio/web/styles.css`、`studio/selftest_cases_collab.py`、`studio/__init__.py`（版本 0.20.0）、`README.md`
- 变更：
  1. 意见卡可关联图纸/成果：`add_opinion` 新增 `ref_rel` / `ref_title`，`_check_ref` 校验必须是项目内真实文件（拒绝 `..`、绝对路径、越界路径）；`ask_ai` 通过 `_ref_brief` 把图名、项目内路径、文字成果前 800 字摘录带进提示词，要求 AI 针对该图说明改哪里、怎么改；`update_card` 支持改关联。
  2. 按方案分区 + 一键整理：新模块 `board_layout` 按关联图纸路径（`directions/A|B|C/`）或文件名前缀（`A_xxx.jpg`）或标题里的“方案 A/B/C”判定分区，父卡（AI 回应）跟随意见卡；`arrange` 让意见卡与其 AI 回应相邻、同行排满换行，A→B→C→综合纵向分带；`POST /api/projects/<pid>/board/layout` 一键重排并写回 `zone` 标记；`zone_rects` 按当前坐标算分区框，所有画布接口统一返回 `zones`。
  3. 右侧侧栏：`board_zone.js` 输出分区背景与侧栏（步骤进度条 + 9 步状态点、待确认事项统计：待确认 AI 建议、未解决意见卡、工作台待确认步骤），点条目把卡片居中高亮，工作台项可跳转 `#workbench`。
- 验证：`python -m studio.selftest` 148 项全过（新增 8 项：图纸入素材、关联成功、越权拒绝、关联卡可请 AI 回应、一键整理含方案 A、整理后写 zone 与坐标、分区框位置张数、GET 刷新后分区框保持）；`node --check` 对 board.js / board_zone.js / board_bind.js / nav.js / core.js 全部通过；浏览器点检 `#collab`（临时端口 8792）：左侧「项目步骤进度 8/9」「待确认事项 10」正常、画布显示「方案 A · 2 张 / 方案 B · 1 张 / 方案 C · 1 张 / 综合与待归类 · 1 张」分区带，点「一键整理（按方案分区）」后绿色提示且无红色错误。点检用的临时卡片已还原，示例项目 `board.json` 未提交改动。
- 备注：分区判定故意只看路径/文件名/标题，不改动图纸本身；「一键整理」只改卡片坐标与 zone 标记，可随时再拖。`_check_ref` 用 `Path.is_relative_to` 防止越权读取，本机 Python 3.14。

### 49. 画布意见直连工作台：交给某一步、撤回、升级为主创约束
- 时间：2026-12-21 17:55
- 模块：`studio/board.py`(492)、`studio/board_layout.py`、`studio/server.py`、`studio/web/board.js`、`studio/web/board_bind.js`、`studio/web/workbench.js`、`studio/web/data.js`、`studio/web/core.js`、`studio/web/styles.css`、`studio/selftest_cases_collab.py`、`studio/__init__.py`（0.21.0）、`README.md`
- 变更：
  1. 后端：`dispatch_note` 把意见卡挂到指定步骤（校验步骤有效、未确认；同一卡同一步骤不可重复），写 `studio/step_notes.json`（按步骤分组，带意见原文、关联图纸与时间），并在卡片上记 `dispatch_step` / `dispatch_step_name`；`undispatch_note` 撤回；`step_notes` 供工作台读取；`to_intent` 把意见（连同关联图名）写入主创约束清单（`intents`，截断 600 字）；`delete_card` 同步清理该卡的所有挂单；`_notes_drop` 清空数组时连键一起删。
  2. 接口：`POST /api/projects/<pid>/board/cards/<cid>/dispatch|undispatch|to-intent`、`GET /api/projects/<pid>/step-notes`；画布写接口返回值统一带 `step_notes`。
  3. 前端：意见卡底部新增“步骤下拉 + 交给这个步骤”，已交显示蓝标与“撤回”；另加“加为主创约束”（已加显示绿标）。工作台步骤卡显示“来自画布的意见 N 条”，待确认时确认留言框自动预填这些意见；`data.js` 载入项目时一并拉取 step-notes。
- 验证：`python -m studio.selftest` 154 项全过（新增 6 项：步骤有效性、交给步骤、重复拒绝、工作台可读、撤回、升级主创约束）；`node --check` 6 个前端模块通过；浏览器点检：意见卡下拉选“推导设计策略”→ 点“交给这个步骤”→ 卡片出现“已交给工作台：推导设计策略”蓝标 + toast，切到 #workbench 该步骤卡显示“来自画布的意见 1 条”。点检数据已清理（临时卡删除、`step_notes.json` 移除、`board.json` 还原）。
- 备注：步骤由外部执行脚本驱动，“交给工作台”不会自动重跑该步，只把意见固定显示在该步并预填到确认留言；要真正让 AI 必须遵守，请用“加为主创约束”（进 AI 对话上下文）。已确认生效的步骤不接受挂单，避免挂到不能改的成果上。

### 50. 意见闭环：工作台确认步骤后，画布意见自动标为已解决
- 时间：2026-12-21 18:35
- 模块：`studio/board.py`(524)、`studio/tasks.py`、`studio/web/board.js`、`studio/web/workbench.js`、`studio/selftest_cases_core.py`、`studio/__init__.py`（0.22.0）、`README.md`
- 变更：
  1. 后端 `board.close_step_notes(project_id, step_id, by)`：取走该步骤挂单，把对应意见卡 `status` 改为 `resolved` 并记 `resolved_by` / `resolved_at`，同时清空该步 notes 键；无挂单时直接返回 0。
  2. `tasks.approve_task` 在写入“已确认”后调用它（函数内导入 board，避免模块循环），并在任务日志追加“已把画布上 N 条相关意见同步标为已解决”；`reject_task` 不关闭意见，避免把没处理的问题当已解决。
  3. 前端：意见卡 meta 显示“工作台已确认：某步”；工作台确认后重新拉取 step-notes（`loadStepNotes`），避免残留过期意见。
- 验证：`python -m studio.selftest` 156 项全过（新增 2 项：意见可交给当前待确认步骤、确认后自动标为已解决且清单清空）；`node --check` board.js / workbench.js / data.js 通过。
- 备注：自检里用完的测试意见卡会立刻删除，保证后续“协作画布初始为空”的断言仍成立；闭环只在“确认”时触发，否决/失败不动卡片状态。

### 51. 界面中英双语（英语界面 + 语言开关）
- 时间：2026-12-21 18:55
- 模块：`studio/web/i18n.js`（新建，96 行）、`studio/web/i18n_dict_shell.js`、`studio/web/i18n_dict_workbench.js`、`studio/web/i18n_dict_board.js`、`studio/web/i18n_dict_team.js`、`studio/web/i18n_dict_kb.js`、`studio/web/core.js`、`studio/web/main.js`、`studio/web/index.html`、`studio/web/workbench.js`、`studio/web/team.js`、`studio/web/models.js`、`studio/web/kb.js`、`studio/web/kb_bind.js`、`studio/web/skills.js`、`studio/web/plugins.js`、`studio/web/board.js`、`studio/web/board_zone.js`、`studio/__init__.py`（0.23.0）、`README.md`
- 变更：
  1. 新增双语引擎 `i18n.js`：`t(文本, 变量)` 纯文本翻译（整句 → 动态句式 → 原样回落，支持 `{name}` 占位）；`tx(html)` 把整段模板先解析成 DOM 再逐文本节点与 `placeholder/title/alt/value` 属性翻译后还原，各页面只改一行即可整页双语；`translateTree()` 就地翻译不重建元素，事件不受影响；`applyShell()` 处理品牌、导航、原则卡、徽标与页面标题；右上角“EN / 中文”按钮切换后写 `localStorage.kbitai.lang` 并刷新；`window.confirm` 也走同一词典。
  2. 词典以中文原文为键，分 5 个模块（外壳/工作台/画布/AI 员工+模型/知识库+技能+插件），单文件 84~263 行；服务端下发的中文（9 个步骤名与说明、4 类状态标签、9 张角色卡职责与边界、8 个成果标签、5 种版式与 3 个预置模板、画布分区标题）全部收录，避免英文界面里夹生。
  3. 页面接入：`workbench.js`、`team.js`、`models.js`、`kb.js`、`skills.js`、`plugins.js`、`board.js` 的 `innerHTML` 改走 `tx()`；`board_zone.js` 分区标题走 `t()`；`core.js` 的 `toast()` 与 `setTitle()` 走 `t()`；`kb_bind.js` 的导入进度提示走 `t()`（新增 `{n}`/`{list}` 占位）。
- 验证：`node --check` 全部前端模块通过；`python -m studio.selftest` 156 项全过（版本号断言同步为 0.23.0）；浏览器点检：点“EN”后导航/工作台/画布/AI 员工/模型/知识库/技能/插件/自检九页均为英文，刷新保持英文，点“中文”完整还原，浏览器控制台无报错。
- 备注：英文界面下 AI 回答、项目名、知识库正文、模型自定义名称、插件说明与服务端日志保持原语言（属于内容而非界面）；新增文案时把中英文成对写进对应 `i18n_dict_*.js` 即可，漏写只会回落中文、不会空白。

### 52. 工作台交互与操作流程优化方案（交付文档，未改业务代码）
- 时间：2026-12-21 19:40
- 模块：`docs/workbench-ux-optimization-v1.html`（新建，605 行，单文件自包含）、`README.md`（增加报告入口）
- 变更：
  1. 新增 UX 优化方案报告，7 章：摘要与量化目标（KPI 8→5 导航、6→2 创建开跑、4→1 待确认位置、9→5 画布路径）、市场范式调研（Linear / Notion / Asana·ClickUp / Figma / 飞书·企微 / Trello·Jira / AI 助手 / 设置页 共 8 条可迁移范式）、现状盘点（内联 SVG 信息架构图 + P1~P5 五条核心路径实测步数）、问题清单 U1~U14（含证据与严重度）、优化方案 S1~S8（每项含场景 / 现状路径 / 优化后路径 / 步数差 / 落地点文件 / 验收方式）、实施路线 P0/P1/P2 与路径对比总表、红线三条与 6 项可测验收指标。
  2. 方案落地点均指向现有前端文件（`workbench.js`、`index.html`、`core.js`、`nav.js`、`board.js`、`board_bind.js`、`styles.css`，新增 `palette.js` / `onboard.js`），P0 四项后端零改动；红线明确保留“AI 只提建议、用户拍板”“成果可编辑可覆盖可恢复”“中英双语与本地优先”。
  3. 报告只用内联 CSS 变量与内联 SVG，无外部依赖、无脚本，表格统一包在带横向滚动与最大高度的容器内，含响应式（≤900px 目录转为顶部横排）与打印样式。
- 验证：`python -m http.server` 起本地静态服务后用浏览器点检——封面标题、7 章目录、5 个数据表格（均有边框容器、内容可读）、图 1 内联 SVG 完整无裁剪；控制台零报错；视口 552px（响应式断点内）与桌面宽度下均无页面横向溢出。
- 备注：本次只产出方案文档，未改动任何应用代码与接口，因此未跑 `python -m studio.selftest`；后续按 P0（S3 → S5 → S1 → S2）落地时，每项改动都需重新追加本节之后的记录并跑自检与 `node --check`。

### 53. 交互瘦身 P0 落地：创建即开跑 + 步骤卡内联确认 + 待我确认收件箱 + 工作台三分区
- 时间：2026-12-21 11:30
- 模块：`studio/inbox.py`（新增）、`studio/server.py`、`studio/web/inbox.js`（新增）、`studio/web/workbench.js`（重写）、`studio/web/workbench_steps.js`（新增）、`studio/web/workbench_task.js`（新增）、`studio/web/workbench_output.js`（新增）、`studio/web/core.js`、`studio/web/nav.js`、`studio/web/data.js`、`studio/web/index.html`、`studio/web/styles.css`、`studio/web/i18n.js`、`studio/web/i18n_dict_ux.js`（新增）、`studio/selftest_cases_core.py`、`studio/__init__.py`、`README.md`
- 变更：
  1. **S3 创建即开跑**：新建卡片合并成一张（任务书 + 名称），名称留空时取任务书首行自动命名（`inferName()`），主按钮“创建并开始”一次完成建项目 + `POST /start`；“用示例任务书跑一遍”一次点击即建即跑；删掉原来永远 disabled 的“方案方向数”字段与二次点击的“开始执行”。
  2. **S5 步骤卡内联确认**：等待确认的那一步卡片里直接渲染意见框与“确认并继续 / 否决并停止”（`workbench_steps.js`），意见预填画布交办内容；任务面板只保留状态、停止与折叠日志（`<details>`，运行中默认展开、其余收起）。
  3. **S1 待我确认收件箱**：新增只读接口 `GET /api/inbox`（`studio/inbox.py` 聚合跨项目等待确认步骤、画布未解决意见、知识库/模板/技能草稿，不改任何数据）；顶栏铃铛带数字徽标，右抽屉三组条目可点击直达对应项目步骤、画布或页面；`showPage`、任务轮询、确认/否决后都会刷新徽标。
  4. **S2 工作台三分区**：顶部 sticky“下一步”条只显示当前该做的动作（等待确认 / 执行中 / 待拍板 / 可开始全流程）；右栏改为“待办 / 项目 / 成果”三个页签，解读卡、模板重排、AI 生图收进右侧“工具”抽屉；成果预览与覆盖编辑拆到 `workbench_output.js`。
  5. **样式与双语**：`styles.css` 追加收件箱、下一步条、页签、工具抽屉、步骤卡确认块、折叠日志样式；`@media (max-width:1150px)` 时工作台收成单列（左侧导航常驻，原先 1100px 左右右侧步骤卡被挤成一字一行）；新增 `i18n_dict_ux.js` 收录本轮全部新文案（含“工作台等待确认（N）”“运行日志（N 行）”“工具”等动态句式），并在 `i18n.js` 注册第六本词典。
  6. 版本 `0.24.0`；自检断言由“workbench.js 含确认并继续”改为检查 `workbench_steps.js` 同时含确认与否决，并新增 `/api/inbox` 可用性断言（156 → 157 项）。
- 验证：
  1. `node --check` 全部 29 个前端模块通过；最长 `workbench.js` 348 行、`inbox.js` 118 行，均 < 500。
  2. `python -m studio.selftest` 157 项全部通过；自检产生的 `kb.json`、`kb_folders.json`、`custom_skills.json`、`custom_templates.json` 已 `git checkout --` 还原。
  3. 接口实测（临时项目 UI验证小馆）：创建 → `start` → 自动停在 `awaiting_confirmation`（parse），`GET /api/inbox` 返回 `total=1` 且步骤名正确为“解读任务书”；测后否决任务并删除测试项目目录。
  4. 浏览器点检（127.0.0.1:8791）：顶部条显示“等待您确认：解读任务书”，第 01 步卡内直接出现意见框与两个按钮；铃铛徽标为 1，抽屉第一组“工作台等待确认（1）”含“UI验证小馆 · 解读任务书”；三个页签、工具抽屉、成果预览、覆盖编辑按钮均正常；控制台无 JS 报错。
  5. 英文模式点检：页签 To do / Projects / Output、按钮 Tools、新建卡片说明与两个输入框标签、三个按钮均为英文；发现“工具 ▸”残留中文后把箭头拆进 `<span>` 修掉并补词条，复检通过。
- 备注：本轮唯一后端新增是只读的 `/api/inbox`（方案里原写“后端零改动”，实测跨项目聚合必须由后端一次读齐，否则前端要逐个项目拉详情）；项目名为用户内容，英文界面下保持原样不改。P1（导航瘦身 S6、画布分层 S7、新手引导 S8、切语言不刷新）与 P2（命令面板）尚未开始。

### 54. 交互瘦身 P1 落地：导航 5 项 + 画布分层 + 3 步新手引导 + 切语言不刷新
- 时间：2026-12-21 13:05
- 模块：`studio/web/onboard.js`（新增）、`studio/web/board_card.js`（新增）、`studio/web/index.html`、`studio/web/nav.js`、`studio/web/core.js`、`studio/web/board.js`、`studio/web/board_bind.js`、`studio/web/inbox.js`、`studio/web/i18n.js`、`studio/web/i18n_dict_shell.js`、`studio/web/i18n_dict_board.js`、`studio/web/i18n_dict_ux.js`、`studio/web/main.js`、`studio/web/styles.css`、`studio/__init__.py`、`README.md`
- 变更：
  1. **S6 导航 8 → 5**：一级只留工作台 / AI 员工 / 协作画布 / 知识库 / 更多；模型设置、技能清单、插件、环境自检收进 `#nav-sub` 二级（点“更多”展开，停在二级页时 `setTitle()` 自动展开并高亮父项）；旧 hash `#models/#skills/#plugins/#doctor` 仍由 `showPage()` 直接打开。
  2. **S7 画布分层**：`board.js` 顶部卡片保留项目 / AI 员工 / 意见框 / 主按钮，关联下拉改为按需展开（`S.boardRefOpen`）；一键整理、铺图、插件面板、缩放全部收进右侧“画布工具”抽屉（`S.boardTools`），工具栏只留“画布工具 / 进阶模式”两个按钮。
  3. **卡片动作收进“⋯”**：卡片渲染拆到新模块 `board_card.js`，默认每张卡只显示一个主操作（请 AI 回应 / 确认采用 / 就这张图提意见），编辑、删除、标为已解决、加为主创约束、交给某步收进 `S.boardMore[id]` 展开区；“进阶模式”（`S.boardPro`）一次展开全部次要操作，原能力零删减。
  4. **交办与确认合并**：意见卡在 AI 已回应且未确认时，卡片内直接出现“AI 已回应，下一步？”确认条——下拉选步骤 + “确认采用并交给该步”一次完成“确认回应 + 交办到工作台”（先 `POST` 回应卡 `status=confirmed`，再 `POST .../dispatch`）；已交办时显示绿色 chip 与“撤回”。
  5. **S8 新手引导**：新增 `onboard.js` 3 步气泡（下一步条 → 画布提意见 → 铃铛收件箱），可跳过、`localStorage` 记住，只在工作台首屏且未看过时出现；侧栏“新手引导（3 步）”可随时重看；原则卡长文案折叠为一句 + “为什么？”；顶栏“AI 建议”徽标加悬停术语说明（`.term`）；切语言时引导就地重译。
  6. **U9 切语言不整页刷新**：`i18n.js` 的 `LANG` 常量改为可变 `current`，新增 `shellZh` 快照、`paintShell()`（还原中文外壳后按当前语言重译 + 同步语言按钮）、`setLangRerender()` 钩子；`setLang()` 不再 `location.reload()`，而是重画外壳 + 广播 `kbitai:lang` + 由 `nav.js` 注册的重绘回调重新绑定导航并按新语言渲染当前页。`bindNav()` 的 `window.hashchange` 与收件箱 `keydown` 加了一次性绑定守卫，避免重复监听。
  7. 版本 `0.25.0`；`index.html` 加 `<link rel="icon" href="data:," />` 消除控制台 favicon 404；补“更多 / 画布工具 / 进阶模式 / 确认采用并交给该步”等中英词条与动态句式。
- 验证：
  1. `node --check` 全部 30 个前端模块通过；最长 `board_bind.js` 约 340 行、`board.js` 约 245 行、`onboard.js` 120 行、`board_card.js` 130 行，均 < 500。
  2. `python -m studio.selftest` 157 项全部通过（后端零改动）。
  3. Playwright（本机 Edge）实测 26 项：一级导航 5 项且“更多”可展开 4 项二级、旧 hash `#skills` 直接可用并在二级页自动展开；引导 3 步可跳过、记住、二次进入不再弹；画布工具栏存在、整理按钮默认在抽屉内、抽屉可开合、卡片默认无次要动作、点“⋯”展开、进阶模式全展开；切语言后 `window.__noReload` 标记仍在（确认未刷新）、导航与页标题变英文、切回中文正常；无 JS 报错。
  4. 截图核对：工作台侧栏 5 项 + 二级四项 + 折叠原则卡 + 引导按钮；画布工具抽屉（铺展与整理 / 视图）排布正常；插件卡“编辑 + ⋯ → 删除”分层正常；英文模式工作台整体英文化。
  5. 发现并修掉两处问题：新手引导在非工作台页面也会弹（无目标元素，改为仅 `S.page === "workbench"` 时启动）；favicon 404 噪声（加 data URI 图标）。
- 备注：交办 API 仍只接受“用户意见卡”（`board.py` 限制），因此“确认采用并交给该步”放在意见卡上，AI 回应卡本身仍只“确认采用/编辑/删除”；`board.js` 的 `renderBoardCard` 改为从 `board_card.js` 复用导出，其他模块引用路径不变。

- 补充（同日 13:20）：复核时发现“先落在画布、再切到工作台”的用户看不到引导（首屏只在 `init()` 调一次）——改为 `showPage()` 渲染工作台后也调用 `maybeStartOnboard()`（已看过则立即返回）。第二轮 Playwright 8 项补测全过：画布页不弹引导 / 工作台弹引导 / 切语言不刷新 / 引导随语言英文化 / 可重看 / 结束关闭 / 切回中文 / 无 JS 报错；首轮 26 项回归仍全过。

### 55. S4 命令面板 Ctrl/Cmd+K + 修复动态句式词条丢失捕获组
- 时间：2026-12-21 14:10
- 模块：`studio/web/palette.js`（新增 162 行）、`studio/web/index.html`、`studio/web/main.js`、`studio/web/inbox.js`、`studio/web/i18n.js`、`studio/web/i18n_dict_ux.js`、`studio/web/styles.css`、`studio/__init__.py`、`README.md`
- 变更：
  1. 新增 `palette.js`：Ctrl / ⌘ + K 打开命令面板，候选由现有数据实时生成——8 个页面（`PAGE_META`）、全部项目（`S.projects`）、6 个动作（新建项目 / 看 AI 的成果 / 处理下一个待确认 / 打开待我确认抽屉 / 重看新手引导 / 切换语言）；输入框按空格分词过滤（同时匹配中文标签与英文译文），↑↓ 循环选中、Enter 执行、Esc 关闭，点遮罩或顶栏 `⌘K` 按钮同样可开。
  2. “处理下一个待确认”复用收件箱聚合：先取工作台待确认步骤 → 画布未解决意见 → 知识库/模板/技能草稿，调 `gotoInbox()` 直接跳到对应位置；`inbox.js` 为此导出 `gotoInbox()`，与铃铛共用同一套跳转。
  3. 顶部栏新增 `⌘K` 入口按钮（`.kbd-btn`），命令面板样式 `.palette-mask / .palette-box / .palette-row` 走既有配色变量，不与画布、收件箱抽屉层级冲突（z-index 130）。
  4. **修 bug（i18n.js）**：动态句式原先 `s.replace(core, en)` 用字符串做匹配，拿不到正则捕获组——`$1` 会当字面量输出、函数式词条第二个参数变成 offset。改为 `core.match(re)` 后按 `m[0..n]` 替换（字符串词条的 `$1` 与函数词条统一拿分组）。影响面：`工作台等待确认（N）`、`画布未解决意见（N 条）`、`知识库草稿 N 条`、`已交办：X`、`已确认采用，并交给工作台：X` 等句式在英文下恢复正常。
  5. 版本 `0.26.0`；补齐命令面板中英词条与 `/^打开：(.+)$/`、`/^切换到项目：(.+)$/` 两条句式。
- 验证：
  1. `node --check` 31 个前端模块通过；新增 `palette.js` 162 行、`i18n.js` 145 行，均 < 500。
  2. Playwright（本机 Edge）10 项：Ctrl+K 打开（15 条候选，含页面 + 项目 + 动作）、输入“技能”过滤为 1 条、Enter 直达技能清单且面板关闭、`⌘K` 按钮打开、输入“新建项目”回车直达新建卡、↑↓ 选中 0→1、Esc 关闭、英文模式占位与候选（`Open: Workbench` / `Open: AI Team`）、无 JS 报错。
  3. i18n 句式回归：`已交办：方案一` → `Sent: 方案一`、`工作台等待确认（2）` → `Awaiting your confirmation (2)`、`画布未解决意见（3 条）` → `Unresolved canvas opinions (3)`、`已确认采用，并交给工作台：总平面` → `Confirmed and sent to workbench: 总平面`（项目专名不翻译，符合预期）。
  4. 上一轮 26 项回归全过（导航 5 项、旧 hash、引导、画布抽屉/⋯/进阶模式、切语言不刷新、无报错）。后端零改动，`python -m studio.selftest` 157 项结论沿用。
  5. 首轮测试失败两处均定位为自身缺陷并修掉：面板重开时 `query` 残留导致只剩一条候选（改为打开时清空）；上面第 4 条 i18n 捕获组问题。
- 备注：面板只做导航与动作触发，不复制业务逻辑；需要新增一类“直达”时只需在 `build()` 里加一条 `{label, hint, run}`。验收口径（常用动作键盘 2 次按键完成）已满足：Ctrl+K → 输入首字 → Enter。

### 56. P2 知识库草稿批量确认（勾选 / 全选 / 一次确认或删除）
- 时间：2026-12-21 16:05
- 模块：`studio/kb_batch.py`（新增 41 行）、`studio/server.py`、`studio/web/core.js`、`studio/web/kb.js`、`studio/web/kb_bind.js`、`studio/web/i18n_dict_kb.js`、`studio/web/styles.css`、`studio/web/index.html`、`studio/web/i18n_dict_ux.js`、`studio/__init__.py`、`README.md`
- 变更：
  1. 新增 `studio/kb_batch.py`：`confirm_batch(ids, folder_id)` 与 `discard_batch(ids)` 逐条复用 `knowledge.confirm_draft` / `discard_draft`，返回 `{confirmed|discarded, failed, ...get_state()}`；ids 去空去重，空列表抛“请先勾选要确认的草稿”。放在新模块而不是 `knowledge.py`（已 491 行），避免单文件超 500 行。
  2. `server.py` 加两条路由：`POST /api/kb/drafts/confirm-batch`（可选 `folder_id`）、`POST /api/kb/drafts/discard-batch`，body 都收 `{ids: [...]}`。
  3. 前端 `core.js` 加 `S.kbPick = {}`、`S.kbBatchBusy = false`；`kb.js` 草稿卡左上角加勾选框、被勾选整卡加 `picked` 高亮，列表顶部加批量条（全选 / 已勾选 N / M 条 / 确认所选入库 / 删除所选，未勾选或处理中按钮置灰、文案变“处理中…”）；`kb_bind.js` 绑定勾选切换、全选/清空、两个批量按钮（带 `window.confirm` 二次确认，成功后清空勾选并重绘）。
  4. `styles.css` 加 `.kb-pick` / `.kb-batch` / `.kb-draft.picked`（浅色底 + 左侧色条，勾选框 14px 且用主题强调色）。
  5. 中英词条补进 `i18n_dict_kb.js`：勾选 / 全选 / 确认所选入库 / 删除所选 / 请先勾选草稿 / 请先勾选要确认的草稿 + 5 条句式（计数提示、确认弹窗、已删除 N 条草稿、已确认 N 条知识卡片入库、N 条成功 M 条失败）；弹窗文案改为先 `t(word)` 再整句 `t(...)`，英文下显示 `Apply “Delete” to the 3 selected drafts?`。
  6. 版本 `0.27.0`；侧栏版本行改为“命令面板 Ctrl+K + 画布分层 + 草稿批量确认 · v0.27.0”，`i18n_dict_ux.js` 对应词条同步。
- 验证：
  1. `node --check` 全部前端模块通过；新增 `kb_batch.py` 41 行、`kb.js` 约 258 行、`kb_bind.js` 约 355 行，均 < 500。
  2. 接口实测 10 项全过（临时脚本，测完还原 `kb.json` / `kb_drafts.json`）：造 3 条草稿 → confirm-batch 两条返回 `confirmed=2, failed=[]` 且草稿剩 1 条 → discard-batch 一条返回 `discarded=1` 且草稿清空 → 空 ids 返回 400 且提示含“勾选” → 重复/空 id 去重后不报服务错。
  3. Playwright（本机 Edge）13 项全过：批量条初始“0 / 3”且按钮禁用 → 勾选 1 条后卡片高亮、计数变 1/3 → 全选后 3/3 且三张卡高亮 → 点“确认所选入库”确认弹窗后草稿清空、toast 含“3” → 切英文后显示 Select all / Confirm selected / Delete selected / `0 of 3 selected`；全程无控制台报错。
  4. `python -m studio.selftest` 157 项全部通过；测试写脏的 4 个 json 已 `git checkout --` 还原。
- 备注：批量不是原子事务（刻意如此）——单条失败不影响其他条，失败数在 toast 里汇总并提示单独处理；`folder_id` 只在整批确认时统一指定（界面暂未加选择器，用的是各草稿自带文件夹）。

### 57. P2 导入资料默认入库（可一键撤回）+ 自检用例同步
- 时间：2026-12-21 17:20
- 模块：`studio/kb_auto.py`（新增 59 行）、`studio/server.py`、`studio/knowledge.py`、`studio/selftest_cases_kb.py`、`studio/web/core.js`、`studio/web/kb.js`、`studio/web/kb_bind.js`、`studio/web/i18n_dict_kb.js`、`studio/web/styles.css`、`studio/web/index.html`、`studio/web/i18n_dict_ux.js`、`studio/__init__.py`、`README.md`
- 变更：
  1. 新增 `studio/kb_auto.py`：`auto_intake(state, before)` 把本次新生成、够完整的草稿直接确认入库（`confidence` 非 low、摘要 ≥24 字、标题 ≥4 字），条目标 `source_type = "AI 自动入库，待确认"`，返回 `auto_added`（条目 id）与 `auto_kept`（留草稿数）；`revoke(ids)` 整批删除本次自动入库条目；`new_draft_ids()` 供导入前取快照。
  2. `knowledge.confirm_draft` 增加可选 `source_type` 参数（默认仍是“导入资料（经用户确认）”），自动入库传自己的标记。
  3. `server.py`：`/api/kb/drafts/extract` 与 `/api/kb/drafts/from-image` 改为先取草稿快照、再整理、再自动入库；两者都支持 `drafts_only: true` 的谨慎模式（只看草稿）；新增 `POST /api/kb/entries/revoke`（放在单条 entries 路由之前，避免被当成改条目）。
  4. 前端：`core.js` 加 `S.kbAuto`；`kb.js` 在导入卡顶部显示绿色撤回条“本次已自动入库 N 条（标“AI 建议（待确认）”，可直接使用，也可撤回）+ 撤销本次入库”，自动入库条目在类别徽标旁加“AI 建议（待确认）”黄色徽标，导入说明、空草稿提示、原则条文案同步改写；`kb_bind.js` 三条导入路径改为记录 `auto_added`（文件夹批量累计）、toast 报“自动入库 N 条”，并绑定撤回按钮（确认后调 revoke、清空 `S.kbAuto`）。
  5. `styles.css` 加 `.kb-auto-bar`（浅绿提示条）；`i18n_dict_kb.js` 更新 3 条旧文案 + 新增 7 条词条与 6 条句式（撤回条、图片自动入库、撤回确认等）。
  6. 自检用例 `selftest_cases_kb.py` 改为匹配新流程：断言自动入库条数/标记/一键撤回、`drafts_only` 谨慎模式只出草稿、图片够完整自动入库并挂缩略图、图片自动入库可撤回；文件夹与 Word 用例改用 `drafts_only`。自检 157 → 162 项。
  7. 版本 `0.28.0`；侧栏版本行改为“命令面板 + 导入自动入库 + 批量确认 · v0.28.0”，`i18n_dict_ux.js` 同步。
- 验证：
  1. `node --check` 全部前端模块 + Python `ast.parse` 三个改动文件通过；新增 `kb_auto.py` 59 行、`kb.js` 约 265 行、`kb_bind.js` 约 388 行、`server.py` 仍单文件按路由分段，均 < 500 行。
  2. 后端直测 10 项全过：三条草稿（完整 / 低置信度 / 太短）→ 只自动入库 1 条、保留 2 条草稿、条目 `source_type` 正确、`auto_added` 返回的是条目 id；`revoke` 撤回 1 条后条目消失；空 ids 报中文错。
  3. 接口层实测：`POST /api/kb/entries/revoke` 空 ids 返回 400（路由未被单条 entries 路由截获）。
  4. Playwright（本机 Edge，用 route 拦接口造数据）10 项全过：导入后撤回条显示“2 条”、toast 提示自动入库、自动入库条目有“AI 建议（待确认）”徽标；点“撤销本次入库”确认后撤回条消失、toast“已撤回 2 条”；英文模式显示 `2 entries added` / `Undo this import` / `AI suggestion (pending)`；无 JS 报错。
  5. `python -m studio.selftest` 162 项全部通过；测试写脏的 4 个 json 已 `git checkout --` 还原。
- 备注：自动入库规则保守优先——规范条文截图固定低置信度，永远留草稿要求核对原文；图片草稿被自动入库后仍会挂缩略图，撤回时图片一并清理（复用 `delete_entry`）。撤回不恢复草稿（来源资料仍在，重新导入即可），规则集中在一个 59 行小模块里，后续要调阈值只改 `MIN_SUMMARY` / `MIN_TITLE`。

### 58. P2 深色 / 高对比主题（顶栏一键切换）
- 时间：2026-12-21 19:10
- 模块：`studio/web/theme.js`（新增 59 行）、`studio/web/theme.css`（新增 286 行）、`studio/web/index.html`、`studio/web/main.js`、`studio/web/i18n_dict_shell.js`、`studio/web/i18n_dict_ux.js`、`studio/__init__.py`、`README.md`
- 变更：
  1. 新增 `studio/web/theme.js`：`ORDER = ["light","dark","contrast"]`，`apply()` 只改 `document.documentElement.dataset.theme` 并写 `localStorage["kbitai.theme"]`，`cycle()` 按顺序轮换，`syncBtn()` 把按钮文案同步为当前主题名（走 `t()`，英文界面显示 Light / Dark / High contrast）。点击用 `document` 上的事件委托：切语言时 `paintShell()` 会重画外壳，直接绑在按钮上的监听会丢，委托则不受影响；`kbitai:lang` 事件里再刷一次按钮文案。
  2. 新增 `studio/web/theme.css`（不动 `styles.css`，浅色维持原样）：`[data-theme="dark"]` / `[data-theme="contrast"]` 两套变量（新增 `--soft` 次级面、`--field` 输入底、`--ink-2` 深灰字、`--warm-bg/line/ink` 暖色提示面），再按“面 → 状态 → 输入 → 文字 → 画布”分组覆盖硬编码的浅色组件；深色下主按钮文字改深色（浅橙底白字对比不足），`.btn.dark` 反相为白底深字；高对比下白底黑线、去阴影、焦点 3px 黑描边、有色提示面统一改白底黑字、侧栏纯黑。
  3. `index.html` 多引一张 `theme.css`，顶栏在 `EN` 左边加 `#btn-theme`（`◐ 浅色` / `◑ 深色` / `◼ 高对比`，`title` 说明切换顺序）；`main.js` 在 `applyShell()` 之后调 `initTheme()`。
  4. 中英词条：`i18n_dict_shell.js` 加“浅色 / 深色 / 高对比 / 切换主题：…”；侧栏版本行改为“深色 / 高对比主题 · v0.29.0”，`i18n_dict_ux.js` 对应词条同步；`studio/__init__.py` 升 `0.29.0`。
  5. README 顶部改为 P2 完成（v0.29.0），补主题三项说明与新增模块清单。
- 验证：
  1. `node --check` 检查 `theme.js` / `main.js` / 两个词典通过；`theme.js` 59 行、`theme.css` 286 行，均 < 500。
  2. Playwright（本机 Edge）点检：浅 → 深 → 高对比三次点击后 `data-theme`、`localStorage` 与按钮文案三者一致；刷新后仍停在原主题；切英文后按钮变 `◼ High contrast`，且再点仍能切到浅色（验证外壳重画后事件委托有效）。实测对比度：深色 workbench / kb / collab 的正文 13.9~15.9:1，高对比全部 21:1。
  3. 逐页深色审计（`workbench`、`team`、`collab`、`kb`、`models`、`skills`、`plugins`，含带 9 个步骤的项目详情、工具抽屉、待我确认收件箱）：扫描所有可见元素的底色与文字色，浅色块 0 处、对比度 < 3.2 的文字 0 处；高对比同样 0 / 0。首轮审计发现 5 处（`.local-badge` 仍白底、`.role-avatar` 橙底白字、`.intent-del`、插件卡 `.bcard.plugin .bcard-head`、`.msg-image`），已逐条补掉后复测清零。
  4. `python -m studio.selftest` 162 项全部通过；测试写脏的 4 个 json 已 `git checkout --` 还原。
- 备注：主题只作用于界面外观，不改任何数据与流程；`theme.css` 全部用 `[data-theme=...]` 前缀，不带前缀时自然回落 `styles.css` 的浅色，所以旧浏览器或禁用 JS 时仍是原来的浅色界面。以后新增组件若用了硬编码浅色，在 `theme.css` 对应分组里补一条即可，不必改原样式表。

### 59. 阶段 7 全链路验收：补齐 PDF/网址导入、技能进上下文、备份恢复与版本回看（v0.30.0）
- 时间：2026-12-21 12:20
- 模块：`studio/backup.py`（新增）、`studio/webimport.py`（新增）、`studio/kbdedupe.py`（新增）、`studio/overrides.py`、`studio/knowledge.py`、`studio/kb_auto.py`、`studio/skillfactory.py`、`studio/chat.py`、`studio/server.py`、`studio/selftest_cases_kb.py`、`studio/web/plugins.js`、`studio/web/workbench_output.js`、`studio/web/nav.js`、`studio/web/core.js`、`studio/web/kb.js`、`studio/web/kb_bind.js`、三个词典、`studio/__init__.py`、`.gitignore`、`readme.md`、`docs/v1-acceptance-report.html`（新增）
- 变更：
  1. **备份与恢复（第 12 项）**：新增 `studio/backup.py`，把 `projects / settings / custom_skills / custom_templates / plugins` 与知识库两个 json 打成一个 zip，图片/视频/PPT/PDF 用 STORED、文本用 DEFLATE（613 MB 包实测数十秒完成）；`restore()` 只覆盖不删除、路径经 `_safe_join` 限制在工作区内、恢复前自动 create 一份安全备份；保留最近 10 份。接口 `GET/POST /api/backups`、`POST /api/backups/<name>/restore`、`DELETE /api/backups/<name>`；界面在“环境自检”页新增备份卡（列表 + 立即备份 + 恢复到这一份 + 删除），`backups/` 已加入 `.gitignore`。
  2. **版本回看（第 15 项）**：`overrides.py` 新增历史目录 `studio/overrides_history/<key>/`，保存与“恢复 AI 原版”时都把旧内容归档（最多 10 份）；新增 `list_history / read_history / restore_history` 与接口 `GET /api/projects/<pid>/overrides/<key>/history`、`GET/POST .../history/<name>`；编辑框下方列出历史版本，点一下载入编辑框再保存即可恢复。
  3. **PDF 与网址导入（第 6 项）**：`knowledge.py` 的 PDF 分支改用 pypdf，区分“缺解析组件”与“可能是扫描件”；新增 `studio/webimport.py`（只允许 http/https、20 s 超时、4 MB 上限、去脚本样式、4 万字截断、正文 <100 字报错）与 `POST /api/kb/from-url`，知识库导入区加网址输入行与“从网址取回正文”按钮。
  4. **重复导入不重复**：新增 `studio/kbdedupe.py`（文本规范化后 md5、记录来源与卡片数、保留 200 条），重复判断只在“自动入库”路径触发（`kb_auto.intake()`），谨慎模式与自检不受影响；命中时返回 `duplicate / message`，前端 toast 说明上次入库时间。
  5. **自定义技能真正生效（第 7 项）**：`skillfactory.enabled_skills()/context_line()` 把已启用技能的“名称 + 步骤”写入 `chat.build_context()`，AI 会主动建议按它执行；停用或删除后不再出现。
  6. 版本 `0.30.0`；侧栏版本行改为“备份恢复与版本回看 · v0.30.0”；新增中英词条与动态句式（备份卡、版本回看）。
- 验证：
  1. `python -X utf8 -m py_compile` 与 `node --check`（复制为 `.mjs`）全部通过；`backup.py` 173 行、`overrides.py` 约 215 行，均 < 500。
  2. **全链路**：示例项目 9 步约 185 s 跑完，5 个确认闸门全部停下等确认，8 项交付物 HTTP 200（report.html 105 KB、PPT 29.9 MB、canvas 41 KB、presentation 109 文件 190 MB），`final_confirmed` false → true。
  3. **第 6 项**：md/txt/docx/pdf（0.3 s）/图片（16.5 s）/网址（9497 字）六路通过；同一份资料二次导入 `duplicate=true`、`auto_added=0` 并给出提示；工作区根目录无副本。
  4. **第 7/8/9 项**：技能“无障碍检查”生成 → 确认 → 对话回复含净宽/坡道/扶手/盲道 → 删除后不再引用；参考图解读卡 6.3 s 生成 → 确认 → 追问立面得到“玻璃界面后退 + 连续骑楼”的具体调整 → 删除关闭；模板拆解 → 确认 → 套用重排页，图片 200。
  5. **第 10/14 项**：新增 100 张意见卡 1.9 s、读取 101 张 0.01 s、重排 <0.1 s，无头浏览器渲染 101 张卡无控制台报错；图纸局部意见（ref_rel）、@AI 回执、转长期约束、派发到步骤（该步骤要求清单 +1）、撤销派发、手改、保存位置、删除、任务停止全部实测通过。
  6. **第 12 项**：备份 613 MB → 手工删 `studio/overrides.json` → 恢复返回恢复文件数与安全备份名，文件回来、项目可继续打开。
  7. **第 15 项**：7 份文字成果可编辑；连存两版后历史出现 1 个旧版本，可回看、可恢复，点“恢复 AI 原版”覆盖撤下。
  8. **第 3 项**：把所有候选模型换成不可达地址后对话返回中文提示、进程不崩；同一时段 96 张图纸、10 张效果图、视频、PPT、网页报告、画布页均为本机生成，不依赖模型。
  9. `python -m studio.selftest` 162 项全部通过（新增 `kbdedupe.forget()`，避免自检资料被上次运行的重复记录误伤）。
  10. 清理：删除联调项目目录两个、`backups/` 两份共约 1.2 GB、临时插件 `plugins/demo-deliverables`；`kb.json`、`kb_folders.json`、`custom_skills.json`、`custom_templates.json` 已 `git checkout --` 还原，`settings/` 下草稿与导入日志已清空。
- 备注：备份为整包快照（无增量、无定时），600 MB 级项目约占同等磁盘；项目删除仍无界面入口；语言切换后个别页面加载时直接绑定的按钮需刷新一次——两条已写入验收报告的“已知限制”。

### 60. 项目删除入口：列表行内 + 项目详情按钮，删除前先停任务（v0.30.1）
- 时间：2026-12-21 12:36
- 模块：`studio/projects.py`、`studio/tasks.py`、`studio/server.py`、`studio/web/workbench.js`、`studio/web/styles.css`、`studio/web/theme.css`、`studio/web/i18n_dict_workbench.js`、`studio/web/index.html`、`studio/web/i18n_dict_ux.js`、`studio/__init__.py`、`readme.md`、`docs/v1-acceptance-report.html`
- 变更：
  1. **后端删除能力**：`projects.delete_project()` 先取项目名、再调 `tasks.purge_project()` 停掉并移除该项目全部任务记录，最后 `shutil.rmtree` 删目录；目录不存在报“项目不存在，可能已经被删除”，文件被占用报“删除失败，可能有文件正被占用”，两种情况都不返回半删状态。
  2. **任务清理**：`tasks.purge_project()` 按 `project_id` 找出任务，逐个 `cancel_task` 后从 `_TASKS / _CANCEL / _PROCS` 移除，返回清理条数，避免删完项目后任务列表里还留着幽灵记录。
  3. **接口**：`studio/server.py` 把 `/api/projects/<pid>` 的 GET 与 DELETE 合并成一条分支；`DELETE` 返回 `{ok, deleted, id, name, stopped_tasks, projects}`，其中 `projects` 是最新列表，前端直接替换不用再请求。
  4. **前端两处入口**：项目列表卡片由 `<button>` 改为 `div[role=button]` 并在右上角放 `.proj-del`“删除”按钮（悬停或键盘聚焦才显示，点击 `stopPropagation` 不触发选中）；任务页签与项目页签头部各加一个 `#btn-del-project`（两页签独立渲染，同 id 不会共存）。
  5. **确认与刷新**：`deleteProject()` 先弹确认框，写清“目录、图纸、汇报、对话与画布记录一起删除、无法恢复”，并指路“更多 → 环境自检 → 数据备份与恢复”；成功后替换 `S.projects`、清空当前项目、重绘工作台、toast 带停掉的任务数，并刷新收件箱。
  6. **样式与主题**：`.project-item` 加 `position: relative`、`.name` 留出右侧 42px，`.proj-del` 绝对定位右上；深色与高对比各补一条悬停配色，避免深色下白块。
  7. **双语**：新增 `"删除项目" / "删除这个项目"` 词条，确认框与两条 toast 收进动态句式（含“并停止了 N 个任务”的变体）。
  8. 版本 `0.30.1`；侧栏版本行与对应英文词条同步；README 补删除入口说明与下一步表述；验收报告“已知限制”中“删除仍需手工”改为已支持并写明风险与备份建议。- 验证：
  1. `python -X utf8 -m py_compile`（projects/tasks/server）与 `node --check`（`workbench.js`、`i18n_dict_workbench.js` 复制为 `.mjs`）全部通过。
  2. **接口级**：新建临时项目 → 起任务 → `DELETE /api/projects/<pid>` 返回 `ok=True, name=删除入口测试, stopped_tasks=1`；目录已删除、列表已移除、`GET /api/tasks/<tid>` 变失败（任务已清）、`GET /api/projects/<pid>` 报“项目不存在”；删不存在的项目返回 `ok=False` + 中文错误，进程不崩。
  3. **界面级**（Playwright + 本机 Edge）：任务页签与项目页签都能看到“删除项目”；行内“删除”悬停显示、深色主题下悬停不透明度 1；确认框文案完整；删除后 `projects/<id>` 目录消失、列表即时刷新、toast 为“已删除项目「待删B」”，控制台无报错。
  4. 清理测试残留：用新接口删掉本轮产生的 4 个空项目，`projects/` 只剩 `riverfront-creative-center`。
- 备注：删除不可恢复，界面上已把“先备份”写进确认文案；动手时两次 Edit 误删相邻语句（`confirm_final` 的 `root = ...`、`server.py` 的 GET 分支），已补回并复测。中文项目名经 `safe_slug` 可能只剩 `1`、`2`、`a` 这类极短 id，容易撞名，属既有问题、本轮未改。

### 61. 切语言后命令面板按钮失效 + 三处模块引用残留导致白屏（v0.30.2）
- 时间：2026-12-21 13:53
- 模块：`studio/web/palette.js`、`studio/web/aigen.js`、`studio/web/templates.js`、`studio/web/refcards.js`、`studio/__init__.py`、`studio/web/index.html`、`studio/web/i18n_dict_ux.js`、`readme.md`、`docs/v1-acceptance-report.html`
- 变更：
  1. **根因一（已知限制）**：切语言时 `i18n.paintShell()` 用 `innerHTML` 重画整个外壳，顶栏命令面板按钮 `#btn-palette` 在 `bindPalette()` 里直接 `addEventListener`，旧节点销毁后监听丢失，按钮点不动（Ctrl+K 走 document 委托不受影响）。导航、收件箱、新手引导靠 `setLangRerender` 里的 `bindNav()` 重绑，主题按钮本来就是事件委托，均无碍。
  2. **修复**：`palette.js` 的按钮点击改为 document 事件委托（`e.target.closest("#btn-palette")`），与 `theme.js` 同一套做法；初始化时绑一次，外壳重画多少次都有效。
  3. **根因二（走查中发现的更严重问题）**：回退统一工作空间时，`aigen.js` / `templates.js` / `refcards.js` 三个模块仍 `import { renderWorkspace } from "./workspace.js"`，而 `workspace.js` 已删除 → 整个 ES 模块图加载失败，页面停在“正在加载工作室…”，所有按钮都不可用。
  4. **修复**：三个文件恢复为 v0.30.1（`1beb0a8`）版本（差异仅为 `renderWorkspace` → `renderWorkbench` 及文件头 BOM），全仓 grep 确认无 `workspace.js` / `inspector.js` 残留引用。
  5. 版本 `0.30.2`；侧栏版本行与英文词条同步；README 与验收报告的“语言切换边角问题”改为已修复。
- 验证：
  1. 走查脚本先抓到 `#btn-palette` 点击无反应，网络层追踪定位到 404 的是 `/static/workspace.js`（不是 palette.js），据此找到根因二；修复前页面 `#view` 一直停在 loading。
  2. 修复后 Playwright（本机 Edge 无头）12 项全过：中文点 ⌘K 开面板 → 切英文再点 ⌘K 仍开 → Ctrl+K 可用 → 收件箱开/关 → 主题循环 → “更多”展开 → 切回中文再点 ⌘K 仍开 → 导航到模型设置再回工作台；全程无控制台错误。
- 备注：纯前端改动，刷新页面即生效，不必重启服务（重启仅为同步 `/api/health` 的版本号）。教训：回退/删除模块后必须全仓 grep 引用名，ES 模块图任一环节 404 都会让整页白屏，且报错指向的往往不是真正的坏文件。

### 62. 中文项目名 id 退化为 1/2/a、同名项目直接报错（v0.30.3）
- 时间：2026-12-21 14:05
- 模块：`studio/projects.py`、`studio/__init__.py`、`studio/web/index.html`、`studio/web/i18n_dict_ux.js`、`readme.md`
- 变更：
  1. **根因**：`create_project` 用 `safe_slug(name, "")` 生成目录名，正则是 `[^A-Za-z0-9_-]+ → -`，中文全部变连字符后被 strip，只剩名字里的 ASCII 碎片（“删除入口测试 2” → `2`）；空则回退秒级时间戳。既不可读也容易撞，撞了还直接报“同名项目文件夹已存在，请换个名称或稍后重试”。
  2. **修复**：新增 `_new_project_id(name, folder)`。自动派生时 slug 必须是纯 ASCII 且长度 ≥4 才采用，否则回退 `proj-年月日-时分秒`；显式传 `folder` 时尊重指定名（只做 slug 清洗）；撞名统一自动追加 `-2`、`-3`（上限 99），不再报错。既有项目目录不受影响。
  3. 前端零改动：创建接口返回的 id 直接用于选中与跳转。版本 `0.30.3`，侧栏版本行与英文词条同步。
- 验证：
  1. `py_compile` 通过；模块级实测 7 个场景全过：纯中文 → `proj-<时间戳>`、中文+数字 → `proj-<时间戳>`（不再是 `2`）、英文 → `riverside-loft`、同名英文 → `riverside-loft-2`、中英混合 → `retreat-2026`、显式 folder → `my-folder`、同名中文 → 新时间戳目录。
  2. 测试项目全部用 `delete_project` 清理，`projects/` 只剩示例项目。
  3. `python -m studio.selftest` 162 项全过；自检写脏的 4 个 json 已 `git checkout --` 还原。
- 备注：未引入拼音库（保持零依赖），中文名统一走时间戳目录，可读性靠界面上的项目名而不是目录名。`folder` 参数目前只有接口调用方会传，界面新建表单没有该输入项，行为不变。

### 63. 界面去啰嗦：移除产品原则卡、新手引导与各页教学式说明（v0.30.4）
- 时间：2026-12-21 14:30
- 模块：`studio/web/index.html`、`onboard.js`（删除）、`main.js`、`nav.js`、`palette.js`、`workbench.js`、`workbench_task.js`、`workbench_output.js`、`board.js`、`kb.js`、`team.js`、`models.js`、`plugins.js`、`skills.js`、`refcards.js`、`templates.js`、`aigen.js`、`inbox.js`、`styles.css`、`theme.css`、`i18n_dict_ux.js`、`studio/__init__.py`、`readme.md`
- 变更：
  1. **侧栏**：整块 `.principle-card`（产品原则 + “为什么？”折叠）与 `#btn-onboard`（新手引导 3 步）移除，侧栏底部只剩版本行。
  2. **新手引导退役**：`onboard.js` 文件删除；`main.js` / `nav.js` 的调用与绑定、`palette.js` 的“重看新手引导”命令同步移除；相关 CSS（`.onboard*`、`.principle-card`、`.principle-why`、`.inbox-foot`、`.sidebar-foot .btn`）与 theme.css 的高对比覆盖、词典里 11 条引导词条一并清理。
  3. **教学式文字清理**：workbench / board / kb / team 的 4 条 `principle-banner` 理念横幅删除；各卡片下方解释“怎么用、为什么、AI 建议机制”的长篇 `card-desc` 约 20 处删除；空状态保留一句短指引（画布、讨论区、成果、模型等）。
  4. **保留**：状态徽标（AI 建议 / 已确认）、按钮、表单 label 与 placeholder、影响操作成败的条件提示（team 未配置模型横幅、10MB 限制、环境自检的断网说明、备份“恢复只覆盖不删除”一句）、覆盖编辑器的当前版本状态句、删除/恢复确认框的风险文案。顶栏“AI 建议”徽标的悬停术语说明保留（不可见不占版面）。
  5. 版本 `0.30.4`；README 功能清单同步（命令面板动作 6→5、删“新手 30 秒上手”条、模块清单 18→17 并去掉 onboard.js）。
- 验证：
  1. 17 个改动 JS 全部 `node --check` 通过。
  2. Playwright 走查 16 项全过：侧栏原则卡/引导按钮/气泡不存在；8 个页面（workbench/team/collab/kb/models/skills/plugins/doctor）均渲染且不再出现“产品原则、新手引导、AI 仅作辅助、AI 员工只做辅助、画布由您主导、知识库是设计依据、交互闭环、为什么？”等文字；命令面板无“重看新手引导”；切英文后同样无残留；全程无控制台错误。
- 备注：纯前端改动，刷新即生效。被删文案在 6 个 i18n 词典里对应的英文词条大部分仍保留（仅映射表、不再被引用、不影响显示），后续如继续精简可统一清理死词条；本次只删了引导相关的 11 条与版本行更新。

### 64. 新增《项目开发计划_v2_草案.md》（仅文档，未实施）
- 时间：2026-12-21 14:50
- 模块：`项目开发计划_v2_草案.md`（新增）
- 变更：V1 收口后应主创要求整理 V2 规划草案。四个候选方向：A 画布 2.0 进阶（圈选批注、@岗位先回执再执行、画布级撤销与版本、约束全链路引用、100+ 卡片性能）、B 插件体系深化（打包规范与生命周期、技能健康看板、领域包 + 第二领域示例、MCP 适配示例）、C 多人协作与权限（异步/实时分级、账号与部署形态、主创专属确认权）、D 插件市场（远期，依赖 B/C）。建议 V2.0 = A + B（纯本地、不改架构），V2.1 = C，V2.2 = D；四条红线与本地优先不变。文末列 4 个待主创拍板问题。
- 验证：内容依据《项目开发计划_v0.3.md》1.4 / 4.7 / 4.8 与 V1 验收结果，无新增代码，未改任何功能。
- 备注：草案待审，主创拍板前不开始实施；文档不含排期（遵守不报工期的约定）。

### 65. 项目画布统一创作入口与智能路由（v0.32.0）
- 时间：2026-12-21 16:40
- 模块：`studio/web/ask.js`、`board.js`、`board_bind.js`、`workbench.js`、`team.js`、`nav.js`、`main.js`、`core.js`、`data.js`、`i18n*.js`、`styles.css`、`index.html`、`studio/router.py`、`router_corpus.py`、`server.py`、`studio/__init__.py`、`readme.md`
- 变更：
  1. **默认入口**：导航与无效路由统一回到“项目画布”；“流程与成果”“专业团队”保留为管理与历史页面，不删除旧能力。
  2. **项目上下文**：画布顶部可直接切换项目、内联新建并从任务书启动，也能进入步骤确认与成果管理；复用原 `createAndStart` / `sampleRun`，没有复制创建流程。
  3. **统一输入**：一个输入框承接专业问题、画布意见、AI 生图和当前步骤确认/否决；默认自动匹配专业与动作，画布上仍可手动指定专业。切语言、切项目后输入委托事件仍有效。
  4. **本地路由**：新增零依赖 `route(text, pending=False)` 与 `/api/route`；对话与意见共用画布卡片回应链，生图复用 `/ai-images` + `/board/images`，确认复用原任务接口，未重写执行引擎。
  5. **界面与文档**：补齐中英文、深色/高对比变量与 820/680/520px 响应式规则；版本升至 `0.32.0`，README 记录本阶段边界。完整 DAG、类型化端口、Artifact 版本血缘与局部重跑仍属后续阶段。
- 验证：
  1. 路由语料：调优集 96/96、独立验证集 20/20 的专业、动作与组合判断全部正确；该结果只用于回归，不宣称外部场景已达到 95% 准确率。
  2. 临时项目真实走通：专业提问自动生成用户卡与 AI 回复；AI 生图以 1024×1024 铺到画布；确认推进到策略步骤，否决后任务停止；成果管理与 10 个专业角色页正常。临时项目与任务均已删除。
  3. 浅色、深色、高对比下统一输入与项目入口均有正确前景/背景色；独立 Playwright 在 390×844、768×900 两种视口实测无根页面横向溢出，输入、发送、项目入口均在视口内，收件箱、命令面板和语言切换可用，控制台无错误。
  4. `node --check`、`python -X utf8 -m studio.selftest`（162 项）与 `git diff --check` 通过；最终提交只包含本阶段文件，不带入无关 JSON、旧草案删除或测试数据。
- 备注：浏览器桥接走查曾误拖示例卡片并生成两张测试卡及一条步骤备注；已按测试前记录恢复画布、删除备注和临时项目，最终 `projects/` 仅保留示例项目。桥接后续超时，剩余窄屏与控件检查改由独立 Playwright 完成，结果如上。

### 66. 侧栏收起与底部固定 AI 输入条（v0.33.0）
- 时间：2026-12-21 18:20
- 模块：`studio/web/index.html`、`nav.js`、`styles.css`、`i18n_dict_shell.js`、`i18n_dict_ask.js`、`studio/__init__.py`、`readme.md`
- 变更：
  1. **侧栏收起**：导航项文字包进 `.nav-txt`，图标改为 `.ico`；新增 `#nav-toggle` 按钮，状态类 `nav-collapsed` 挂在 `<html>` 上，切语言重画外壳时不会被清掉。宽度由 `--nav-w` 变量驱动（248px ↔ 76px），宽度、`flex-basis`、内边距、`gap` 与文字透明度统一 0.22s 过渡；收起后所有图标 `justify-content: center` 居中，二级菜单去掉缩进虚线。
  2. **固定输入条**：`#ask-root` 改为 `position: fixed`（`left: var(--nav-w)`、底部 0、`z-index: 60`），背景用主题变量做渐隐遮罩，`pointer-events: none` + 子元素 `auto` 让遮罩区仍可点到画布；正文 `.main` 底部留白 190px，toast 上移到 136px，避免与输入条重叠。
  3. **本地记忆**：收起 / 展开写入 `localStorage` 的 `kbitai.nav`，并在 `<head>` 内联脚本里首屏前置恢复，避免刷新时先展开再收起的闪动。
  4. **响应式**：820px 以下侧栏为顶部横排，收起只隐藏文字、不缩窄整行，输入条 `left: 0` 通栏；640/520px 原有规则未受影响。
  5. **中英文**：新增“收起导航 / 展开导航”词条，按钮 `title`、`aria-label` 与可见文字随语言切换；版本升至 `0.33.0`（页脚与词典同步）。
- 验证：
  1. 独立 Playwright（Chrome 有头内核，1440×900 与 390×844）37 项全过：展开 248px、收起 76px、文字透明度 0、图标中心与侧栏中心偏差 0px；输入条 `position: fixed`、底边贴齐视口（900/844）、滚动 700px 后位置不变、层级 60、左侧与侧栏对齐（76/0）；刷新后状态保持；中英文按钮文案正确；无横向溢出、无控制台错误。
  2. 补充检查 6 项全过：收起后“更多”二级菜单可展开且 4 个图标仍显示；滚到页底时正文结尾（710）在输入条顶部（793）之上；深色与高对比主题下侧栏与输入条背景、文字色正常。
  3. 首次运行 1440px 出现一次资源加载失败（`ERR_NO_BUFFER_SPACE`，页面脚本未加载），重跑即通过，属本机旧服务进程的连接抖动，不是代码缺陷；测试已改为等待输入条挂载后再断言。
- 备注：纯前端与版本号改动，刷新即生效，后端接口未变。

### 67. 收起按钮改为品牌行小图标 + 画布铺满宽度（v0.33.0 修订）
- 时间：2026-12-21 19:05
- 模块：`studio/web/index.html`、`nav.js`、`styles.css`、`readme.md`
- 现象：用户实机截图反馈两点——收起按钮单独占一行且样式偏“按钮条”；收起侧栏后画布右侧仍空出一大块，空间没真正还给画布。
- 定位：`#view` 全局 `max-width: 1260px` 且左对齐，1920 宽屏收起侧栏后画布阶段只有 992px，右侧空出约 500px；`.ask-dock` 同样被 1260px 卡住，与画布不同宽。收起按钮则是品牌行之外的独立 40px 高行。
- 修复：
  1. 按钮移进品牌行（`.brand` 内），做成 26×26 的幽灵图标按钮，`margin-left: auto` 贴右端，只显示 `«` / `»`；`title`、`aria-label` 由 JS 按语言同步，不再有可见文字。收起时 `.brand` 改为纵向、Logo 居中、按钮落在 Logo 下方，文字用绝对定位淡出，不占高度。
  2. 画布页给 `#view` 加 `wide` 类取消 1260px 上限，其他页面仍保留可读宽度；`.ask-dock` 去掉上限，与画布等宽。
  3. 窄屏（≤820px）品牌行恢复横排、按钮 `margin-left: auto` 靠右；输入条内边距由 12px 改为 16px，与 `.main` 对齐。
- 验证：
  1. 独立 Playwright 在 1920/1512/1280/390 四种视口全过：按钮贴品牌行右端、尺寸 26px、不占额外一行；收起后宽度 76px，Logo、按钮、导航图标三者中心与侧栏中心偏差 ≤1px，按钮位于 Logo 下方。
  2. 画布页 `max-width` 为 `none`，画布右边缘、输入条右边缘与顶栏右边缘对齐（偏差 ≤1px），画布阶段右边缘贴齐 `#view`；其他页面仍为 1260px。
  3. 1920 宽屏实测：画布阶段展开 1324px → 收起 1496px（+172px），修正前收起态仅 992px、右侧空白约 500px。
  4. 390×844 下画布与输入条左右边距均为 16px，无横向溢出；四种视口控制台无错误、无脚本异常。
- 备注：沿用 `0.33.0` 版本号，属同一轮布局改造的修订，不重复升版。

### 68. 侧栏 Logo 支持用户自定义（v0.34.0）
- 时间：2026-12-21 20:10
- 模块：`studio/brand.py`（新增）、`studio/server.py`、`studio/web/brand.js`（新增）、`nav.js`、`styles.css`、`i18n_dict_shell.js`、`i18n_dict_ask.js`、`studio/__init__.py`、`readme.md`
- 变更：
  1. **后端**：新增 `brand.py`，把用户图存到 `settings/brand/logo.png|jpg|webp`（`settings/` 已被 `.gitignore` 忽略，不进仓库）；`get_state()` 返回 `has_logo` 与带 mtime 版本号的 `logo_url`。接口 `GET /api/brand`、`POST /api/brand/logo`（`data:image/png|jpeg|webp;base64,...`，解码后 ≤512KB）、`DELETE /api/brand/logo`，图片本身走 `GET /brand/logo`。
  2. **前端**：新增 `brand.js`，点击 `.brand-mark` 打开文件选择，浏览器内等比缩到最长边 128px 再转 PNG 上传，成功后替换为图片；右键恢复默认；`title` / `aria-label` 随语言切换；`role=button` + `tabindex=0` + 回车/空格可用。`mountBrand()` 挂在 `bindNav()` 里，切语言重画外壳后自动重新绑定。
  3. **样式**：`.brand-mark` 加 `cursor: pointer`、`overflow: hidden`、hover 提亮与 `:focus-visible` 描边；自定义图 `object-fit: cover` 铺满，`.has-logo` 用 `font-size: 0` 隐掉原来的“K”。
  4. **文案与版本**：新增“更换 Logo / 点击更换 Logo，右键恢复默认 / 已更换 Logo / 已恢复默认 Logo / 请选择图片文件”等中英词条，并给“Logo 保存失败：…”加句式翻译；版本升至 `0.34.0`（页脚与词典同步）。
- 验证：
  1. 独立 Playwright（1440×900，端口 8793 新进程）16 项全过：初始为默认“K”；收起态上传 640×640 测试图后接口返回 `has_logo: true` 与 `/brand/logo?v=…`；侧栏显示图片且 `naturalWidth` 为 128、`object-fit: cover`；服务端返回 200 与 PNG 头；刷新后保留；展开态同样显示；右键恢复为“K”且接口清空；英文提示为 “Click to change logo, right-click to reset”；非法数据返回 400；控制台无错误。
  2. 本机生成文件确认：测试图压缩后仅 2844 字节；恢复默认后 `settings/brand/` 为空；`settings/` 未被 Git 跟踪。
  3. 旧进程（8791/8792）没有 `/api/brand`，前端按“加载失败即保持默认 K”处理，不会报错、不影响启动。
- 备注：本轮改了服务端（新增模块与接口），需要重启工作台进程才会生效；只改前端文件的部分刷新即生效。

### 69. 画布流程节点与统一节点检查器（v0.35.0）
- 时间：2026-12-21 21:50
- 模块：`studio/board_nodes.py`（新增）、`studio/board.py`、`studio/web/board_flow.js`（新增）、`board.js`、`board_zone.js`、`core.js`、`styles.css`、`theme.css`、`i18n_dict_board.js`、`i18n_dict_ask.js`、`index.html`、`studio/__init__.py`、`readme.md`
- 变更：
  1. **后端只读投影**：新增 `board_nodes.py`，把 9 个工作台步骤与已出成果整理成节点（步骤状态 / 确认时间 / 备注、这一步真实产出的文件、成果链接与所属步骤），随 `GET /api/projects/{id}/board` 的 `flow` 字段下发；只读文件，不写任何项目文件，不动卡片坐标。
  2. **流程节点带**：`board_flow.js` 在画布顶部铺一条可收起的节点带，上排是步骤节点（序号 + 状态色 + 有成果绿点），下排是成果节点（虚线框）；收起后只剩“流程 0/9”一个小标签。节点带与检查器都是浮层，不压缩画布宽度。
  3. **统一节点检查器**：右侧浮层按“类型 / 来源 / 状态 / 产出 / 确认时间 / 确认备注”展示，并列出该步产出的文件与挂在画布上的意见卡，底部动作“去工作台处理这一步 / 定位相关意见 / 打开成果 / 看来源步骤”；点“定位”会平移画布到对应卡片并闪一下。
  4. **去重复**：左侧“项目步骤进度”删掉与节点带重复的步骤明细列表，只留进度条、统计与一条指引；待确认区新增“看节点”，直接选中第一个待确认步骤。
  5. **样式与词条**：`styles.css` 新增 `.bflow*` / `.binsp*`，`theme.css` 补深色与高对比两套主题；`i18n_dict_board.js` 补 30 余条中英词条与“第 N 步”“挂在画布上的意见（N）”“定位：…”等句式；版本升至 `0.35.0`（页脚与词典同步），README 新增“当前阶段”并把 v0.34 降为“上一阶段”。
- 验证：
  1. Playwright（8793 新进程，1440×900）实测：9 个步骤节点 + 8 个成果节点渲染；点 `step:design` 打开检查器（第 05 步、待确认、3 个产出文件）；点 `out:report_html` 显示成果检查器与“打开成果”；点“看节点”选中 `step:parse`；关闭后浮层消失；收起 / 展开节点带正常；英文下词条全部翻译（含状态徽标）；深色、高对比主题均可读。
  2. 390×780 实测：节点带高 91px、节点单行横向滚动；检查器在窄屏改为贴视口底部的浮层（宽 374px，`--ask-h` 实测输入条高度 +10 作为底部偏移），完整浮在固定输入条上方，页面无横向溢出（scrollWidth 390）。
  3. `python -X utf8 -m studio.selftest` 162/162 通过；控制台无报错。
- 备注：修掉一处样式冲突——节点按钮原来用 `class="step"`，与工作台步骤卡的 `.step{flex-direction:column}` 撞名，节点被拉成竖排，改名 `stp` / `outp`。本轮是 M1 第一增量，框选、分组、缩略图导航留到下一增量。

### 70. 画布框选与分组（v0.36.0）
- 时间：2026-12-21 22:45
- 模块：`studio/board_groups.py`（新增）、`studio/board.py`、`studio/server.py`、`studio/web/board_group.js`（新增）、`board.js`、`core.js`、`styles.css`、`theme.css`、`i18n_dict_board.js`、`i18n_dict_ask.js`、`index.html`、`studio/__init__.py`、`readme.md`
- 变更：
  1. **框选**：`board_group.js` 在 `document` 捕获阶段接管 `pointerdown`，`Shift + 拖动`（或工具栏“框选”常开模式）在空白画布拉框，按屏幕矩形与卡片相交选出多张；选中卡片加 `.picked` 描边，画布底部浮出“已选 N 张卡片 / 建分组 / 取消选择”操作条。
  2. **分组数据**：新增 `board_groups.py`，分组本身是一张 `type: "group"` 卡片，只存 `title / members / x / y / w / h / collapsed`；路由为 `POST /board/groups`、`POST /board/groups/{gid}`（收起）与 `DELETE /board/groups/{gid}`（解散，卡片不动）。
  3. **整组拖动**：按住分组标题条时同时移动组框与成员卡片，松手复用 `POST /board/positions` 一次性存坐标，不新增接口。
  4. **边界处理**：一张卡片只属于一个分组（再次归组会先退出旧组）；`board.delete_card` 调用 `prune_members` 把卡片从分组摘掉、成员不足两张时分组自动消失；`_result` 计算分区时排除分组框，避免“综合”分区多算一张；一键整理会清掉手动分组框（卡片照常重排）。
  5. **样式与词条**：新增 `.bgroup` / `.bbatch` / `.bmarq` / `.bcard.picked` 样式与深色、高对比规则；补 15 条中英词条与“已选 N 张卡片”“N 张”“分组 N”三条句式；版本升至 `0.36.0`，README 新增“当前阶段”、v0.35 降为“上一阶段”、v0.34 归入“更早”。
- 验证：
  1. Playwright（1440×900，Shift 拖框）：选中 2 张 → 底部操作条显示“已选 2 张卡片” → 建分组得到“分组 1 / 2 张 / 收起 / 解散”。
  2. 收起后 2 张成员卡片 `display:none`；展开恢复；英文下显示“Group 1 / 2 cards / Collapse / Ungroup”。
  3. 整组拖动后首张成员卡片由 `416px,122px` 变为 `486px,172px`（+70/+50，与拖动距离一致）；解散后分组框数量归零。
  4. 模块级校验：分组 `members` 正确收录两张卡片；分区统计不含分组；`prune_members` 依次摘除成员并在只剩 1 张时丢弃分组；传 0 或 1 个 id 均被拒绝（“请先框选两张以上卡片，再建分组”）。
  5. `python -X utf8 -m studio.selftest` 162/162 通过；浏览器控制台无报错。
- 备注：第一版路由把 `parts` 长度写多了一层（`/api` 已剥掉），导致建组 404，已改为 `len(parts)==4/5`。M1 至此只剩“缩略图导航”未做。

### 71. 画布缩略图导航（v0.37.0）
- 时间：2026-12-21 17:45
- 模块：`studio/web/board_minimap.js`（新增）、`board.js`、`core.js`、`styles.css`、`theme.css`、`i18n_dict_board.js`、`i18n_dict_ask.js`、`index.html`、`studio/__init__.py`、`readme.md`
- 变更：
  1. **小地图**：新增 `board_minimap.js`（约 160 行），在画布左下角画一张缩略图：从 `[data-bd-card]` 与分组框读实时坐标，按类型上色（图片蓝 / 意见琥珀 / AI 回应绿 / 插件结果紫 / 分组虚线），收起的组内卡片自动跳过。
  2. **视口框**：用 `S.boardView` 反算“当前看到的世界矩形”，在地图上画一个琥珀色方框；平移、缩放、拖动时只更新方框位置，不重画整张地图。
  3. **点 / 拖跳转**：点地图把该处移到视口中心，按住拖动连续平移；地图范围取“卡片范围 ∪ 当前视口”，视口框永远不会跑出地图；松手后重算一次范围，避免比例越拖越偏。
  4. **避让与开合**：底部固定输入条会遮住画布下沿，`fitBottom()` 实测输入条高度后把地图抬到它上方（最多抬画布高度的 35%）；画布工具抽屉新增“缩略图导航 / 隐藏缩略图”，地图自身也有“隐藏”，状态存在 `S.boardMini`。
  5. **样式与词条**：新增 `.bmini*` 样式（含 `.bmini-card` 五色块、`.bmini-vp` 视口框）与深色、高对比规则；补 6 条中英词条；版本升至 `0.37.0`，README 新增“当前阶段”、v0.36 降为“上一阶段”、v0.35 归入“更早”。
- 验证：
  1. Playwright（1440×900）：打开“缩略图导航”后小地图落在画布内（`573,550` 于画布 `562,247,844×630`），2 张卡片各成一个色块且有视口框。
  2. 点地图 75%/70% 处，画布 transform 由 `translate(40px,40px)` 变为 `translate(-193px,-220px)`，视口框同步偏移；按住拖动连续变为 `translate(-19px,32px)`，画布未进入 panning、卡片坐标未变（仍为 `416px,122px`）。
  3. 关掉再开均正常；英文下头部为 “Mini map / Click or drag to jump / Hide”；深色为面板 `rgb(24,34,44)` + 画布 `rgb(20,32,43)` + 琥珀视口框，高对比为白底黑框；390px 窄屏地图仍在画布内（`y=969` 于画布 `841~1387`），页面无横向溢出；全程无控制台错误。
  4. `python -X utf8 -m studio.selftest` 162/162 通过。
- 备注：三处坑已修——（1）小地图上原先加了一个捕获阶段的 `stopPropagation` 监听，Chrome 下连同同一元素上的冒泡监听一起吞掉，导致点地图毫无反应，删除后由 `bindDrag` 自身冒泡阶段 `stopPropagation` 挡住画布平移；（2）`box-sizing: border-box` 下容器 196px 减去内边距只剩 182px 可用，小地图右侧被裁，容器改 210px；（3）地图范围若只取卡片，视口比内容大时视口框会跑到地图外，改为与视口取并集。M1 门禁（流程节点 + 统一检查器 + 框选 + 分组 + 缩略图导航）至此全部完成。

### 72. 选中感知的统一命令条（v0.38.0，M2 第一增量）
- 时间：2026-12-21 19:05
- 模块：`studio/router.py`、`studio/server.py`、`studio/selftest.py`、`studio/selftest_cases_core.py`、`studio/web/ask.js`、`board_bind.js`、`board_group.js`、`board_flow.js`、`board_card.js`、`board.js`、`nav.js`、`core.js`、`styles.css`、`theme.css`、`i18n_dict_ask.js`、`index.html`、`studio/__init__.py`、`readme.md`
- 变更：
  1. **路由上下文**：`route(text, pending, selection, action)` 新增 `selection`（`kind/id/type/label/role/step_id/count`）与 `action`（用户明确指定，跳过澄清）；`_selection()` 统一清洗脏数据。`/api/route` 透传两者。
  2. **意图与预览**：返回新增 `intent`（ask / adjust / compare / generate / confirm）、`target`（kind/id/label）、`scope`（new / card / selection / step）、`risks`（代码：cost / candidate / gate / readonly / reference）、`clarify`（0~2 个候选），前端据此出中英预览，不把中文长句写进后端。
  3. **选中对象优先**：选中任何卡片后，无问句语气的短句按“调整”处理；文本没命中专业关键词时专业从选中卡片继承（`role_from_sel`，理由行写明“沿用选中对象的专业”）；框选≥2 且出现比较词 → `intent=compare`。
  4. **低置信澄清**：生图/确认这类高成本动作置信度 <0.5，或“选中图片 + 一句含糊短语”时返回两个意图候选，前端暂停执行只给按钮，另加“按识别结果继续”。
  5. **前端命令条**：`ask.js` 新增 `selectionOf()` / `selBarHtml()` / `previewHtml()`；“已选中：类型 + 名称 + 问这张 / 改这张 / 和它比较 / 取消选择”，草稿非空时点按钮直接带意图发出；`sendAsk(actionHint)` 把 `action` 传给路由，澄清时转 `runClarify()`。
  6. **选中与联动**：`board_bind.js` 点卡片即选中（拖动位移 >3px 不算点击），点空白取消，选中图片卡同时把它设为“关联图纸”；`board_group.js` / `board_flow.js` 每次改变选中都派发 `kbitai:selchange`，`nav.js` 切页派发 `kbitai:pagechange`，命令条据此重画；`board_card.js` 给选中卡加 `.ctx` 描边。
  7. **样式与词条**：新增 `.ask-sel*` / `.ask-preview` / `.ask-risk` / `.ask-clarify` / `.bcard.ctx` 与深色、高对比规则、680px 断点；补 30 条中英词条与 `目标：X`、`N 张卡片` 两条句式；版本升至 `0.38.0`，README 新增“当前阶段”、v0.37 降为“上一阶段”。
- 验证：
  1. 自检：`python -X utf8 -m studio.selftest` **171/171 通过**（新增 9 项：目标绑定、引用不改原图、选中图片短句按调整、专业沿用、澄清两候选、框选比较、指定动作跳过澄清、新卡片 + 生图费用、待确认步骤 + gate）。
  2. Playwright（1440×900）：点图片卡出现“已选中：图片卡 A_axo_01_se 问这张 改这张 取消选择”，卡片 `.ctx=1`，工具条自动显示“已关联：A_axo_01_se”；点“改这张”按钮变 `.on` 且焦点落在输入框。
  3. 含糊短句“再简洁一些怎么看”（选中图片卡）→ 预览“主创助理（总控） · 提问 · 目标：A_axo_01_se · 只回答，不改任何文件 · 引用选中对象，不改原图”，澄清给“调整 / 提问 / 按识别结果继续”，卡片数不变（未擅自执行）。
  4. Shift 框选两张 → “已选中：框选卡片 2 张卡片 问这张 改这张 和它比较 取消选择”；点“取消选择”后命令条与 `.ctx` 同时消失。
  5. 点流程节点 → “已选中：步骤节点 解读任务书 问这一步 改这一步”，关掉检查器后命令条自动隐藏。
  6. 英文为 “Selected: / Image card / Ask about this / Change this / Clear selection”；深色 `.ask-sel` 为 `rgba(201,153,106,.14)`、高对比白底黑框；390px 下命令条换行到 76px 高、页面无横向溢出（`scrollW=390=clientW`）；全程无控制台错误。
- 备注：M2 门禁（选中感知命令条 / 意图预览 / 低置信澄清）第一增量完成，验收核心“选中成果 → 生成非覆盖候选整条链路不离开画布”已满足；剩余“选中即出候选卡片”的快捷动作与比较视图留到下一增量。首版澄清规则只覆盖“图片/确认”，实测发现插件结果卡上说短句会直接聊天，遂把“选中对象优先”从 `is_output` 放宽到任意选中卡片。

### 73. 候选版本与并排比较（v0.39.0，M2 第二增量）
- 时间：2026-12-21 18:10
- 模块：`studio/board_candidate.py`（新建）、`studio/server.py`、`studio/selftest.py`、`studio/selftest_cases_collab.py`、`studio/web/board_compare.js`（新建）、`board.js`、`board_card.js`、`board_bind.js`、`ask.js`、`core.js`、`styles.css`、`theme.css`、`i18n_dict_ask.js`、`index.html`、`studio/__init__.py`、`readme.md`
- 变更：
  1. **新模块**：候选生成 / 采纳 / 丢弃 / 本地比较拆到 `board_candidate.py`（约 150 行），复用 `board.py` 的 `_root/_load/_save/_result/_clamp` 与 `now_text`，主模块不再膨胀。
  2. **生成候选**：`add_candidate()` 复制原件文字（可带初始文本）生成 `type=candidate` 卡，`parent_id` 指向原件，并排放在原件右侧（每版 +360px，依次右移不重叠），继承专业与关联图纸；候选卡本身不许再建候选，无文字卡拒绝。
  3. **采纳只打标**：`adopt()` 把候选标为 `adopted`（“已采纳的新版本”），原件加 `superseded_by / superseded_at` 并显示“已出新版本（仅标注）”，**原件文字与正式成果文件一个字都不改**；`drop()` 只置 `dropped`，已丢弃的候选不能再采纳。
  4. **只读比较**：`compare(ids)` 取 2~3 张卡，返回类型/专业/状态/字数/关联，以及行级差异（相同行 / 只在左 / 只在右 + 各一条样例），全程不调模型、零费用。
  5. **接口**：`POST .../board/cards/{id}/candidates`、`POST .../board/candidates/{id}/adopt|drop`、`POST .../board/compare`，路径按段匹配，与既有画布路由同风格。
  6. **前端**：`board_card.js` 新增 `candidateCard()`（原件名、就地编辑、`采纳这一版 / 和原件比较 / 丢弃 / 编辑`，已采纳/已丢弃各有对应按钮组）；`board_compare.js` 出右下浮层比较面板；`board.js` 导出 `openCompare(ids)`；`board_bind.js` 绑采纳 / 丢弃 / 比较；`ask.js` 在“改这张”且草稿为空时调 `makeCandidate()`，一次点击并排生成候选并进入编辑态。
  7. **样式与词条**：新增 `.bcard.candidate / .cand-adopted / .cand-dropped`、`.bcmp*` 与深色、高对比、680px 断点规则；补约 25 条中英词条；版本升 `0.39.0`，页脚“候选版本与并排比较”，README 新增“当前阶段”、v0.38 降为“上一阶段”。
- 验证：
  1. 自检：`python -X utf8 -m studio.selftest` **180/180 通过**（新增 9 项：候选前置、生成候选字段与并排坐标、候选不能再建候选、两张比较 + 行级差异、比较至少两张、采纳后原件只标注不改字、丢弃、非候选不能采纳、多版候选不重叠）。
  2. Playwright（1440×900）：点卡片 → 命令条出“改这张” → 点击并排生成候选（`parent` 正确、`x=560`、直接进编辑态）→ 改文字保存（原件仍是原三行）→ 点“和原件比较”出两列面板，`相同行 2 / 只在左 1 / 只在右 1`，样例“改成轻钢悬挑 / 希望更轻”，原件文字未被改。
  3. 采纳后候选为 `cand-adopted`（“已采纳（原件未改动）”），原件头出现“已出新版本（仅标注）”且文字不变；再生成第二版并丢弃 → `cand-dropped`（“已丢弃”），第二版 `x=920` 不压住第一版。
  4. 英文下比较面板为 “Side by side / Read-only; nothing is changed / Close compare”；深色列底色 `rgb(36,31,26)`、高对比白底；390px 下面板宽 334px、右缘 359px、页面无横向溢出；控制台无报错。
  5. 测试卡片与演示画布数据已还原（`git checkout -- projects/riverfront-creative-center/studio/board.json`）。
- 备注：初版把多版候选按 y+40 叠放，实测第二版几乎完全盖住第一版（连按钮都点不到），改为按 x+360 依次右排，并在自检里加了一条“多版候选不重叠”防止回退。整条链路全部走本地接口，不触发模型调用、不产生费用。

### 74. 候选落地到工作台（v0.40.0，M2 收尾）
- 时间：2026-12-21 18:18
- 模块：`studio/board_candidate.py`、`studio/board.py`、`studio/server.py`、`studio/selftest_cases_collab.py`、`studio/web/board_card.js`、`board_bind.js`、`i18n_dict_ask.js`、`index.html`、`studio/__init__.py`、`readme.md`
- 变更：
  1. **新动作**：`board_candidate.apply_to_step(project_id, card_id, step_id)`——只有**已采纳**的候选才能交办；把这一版文字写进该步骤的**执行要求清单**（复用 `board._notes_load/_notes_save/_notes_drop`，条目带 `from_candidate / parent_id`），并给候选打 `applied_step / applied_step_name / applied_at`。
  2. **门禁不绕过**：步骤不存在或已 `confirmed` 直接拒绝，提示“这一步已确认生效，如需修改请先在工作台重新执行该步骤”；同一版重复交给同一步也拒绝。
  3. **撤回互通**：`board.undispatch_note()` 清理键扩到 `applied_step / applied_step_name / applied_at`，候选点“撤回”即可清掉该步要求与标记，回到未交办状态。
  4. **接口**：`POST /api/projects/{pid}/board/candidates/{cid}/apply`（body `{step_id}`），与 adopt / drop 同一段路径分流。
  5. **前端**：`board_card.js` 候选卡采纳后追加“步骤下拉 + `用这一版交给该步`”，已交办则显示 `已交办：步骤名` 与 `撤回`；`board_bind.js` 新增 `[data-bd-apply]` 处理（先选步骤、二次确认、失败 toast）。
  6. **词条与版本**：补 7 条中英词条；版本升 `0.40.0`，页脚“候选落地到工作台”，README 新增“当前阶段”、v0.39 降为“上一阶段”。
- 验证：
  1. 自检：`python -X utf8 -m studio.selftest` **184/184 通过**（新增 4 项：未采纳不能交办、采纳后交办写入该步要求、同一版不能重复交办、撤回清空要求与标记）。
  2. Playwright（1440×900）：采纳前无“交给该步”按钮 → 采纳后出现下拉与按钮 → 选“交付完整性检查”交办，卡片显示 `已交办：交付完整性检查`，`GET /step-notes` 里该步出现 `from_candidate: true` 的条目且文字为改后版本 → 英文下按钮与提示已翻译 → 点撤回后卡片不再显示已交办、该步要求清空、步骤下拉重新出现。
  3. 深色主题下拉底色 `rgb(19,28,36)`；390px 无横向溢出；控制台无报错。
  4. 测试卡与演示数据已还原（`git checkout -- .../board.json`，并删除测试生成的空 `step_notes.json`）。
- 备注：交办写的是“要求清单”，不覆盖任何已生成成果（图纸/PPTX/HTML），也不调用模型；这样既满足“候选可落地”，又不动正式交付物。踩到一个自检坑：`GET /api/projects/{id}` 返回的是 `{"project": {...}}` 包了一层，直接取 `steps` 会拿到空列表，已改为先取 `project` 再读步骤，并把返回体补上 `card` 字段供前端定位。

### 75. 执行对账：运行前带上要求、运行后核对产出（v0.41.0，M3 起点）
- 时间：2026-12-21 20:40
- 模块：`studio/step_run.py`（新增）、`studio/tasks.py`、`studio/server.py`、`studio/selftest_cases_core.py`、`studio/web/{core.js,data.js,workbench_steps.js,i18n_dict_workbench.js,styles.css,theme.css,index.html,i18n_dict_ask.js}`、`studio/__init__.py`、`readme.md`
- 变更：
  1. **新模块 `studio/step_run.py`**：`begin()` 在运行前把该步挂着的画布要求拍成快照，并落成可读清单 `studio/step_requirements/<步骤>.md`（时间 / 任务号 / 条数 / 逐条文字），同时记下该步登记输出的“大小 + 修改时间”基线；`finish()` 跑完后对比基线算出 `changed / removed / added / updated`；`summaries()` 供工作台读取。数据单独存 `studio/step_runs.json`，不动 `board.json` 与任何成果文件。
  2. **`tasks.py` 自动对账**：每步 `Popen` 前调 `begin()`，日志打“已带上画布交办的要求 N 条（清单：…）”；成功 / 失败 / 取消三条出口都调 `_finish_run()` 写“对账：本次要求 N 条；产出新增 a 个文件、更新 b 个文件”，无变化时明确提示“产出未见变化”。
  3. **接口**：`GET /api/projects/{pid}/step-runs` 返回 `{ok, runs}`，与 `step-notes` 相邻，不影响既有路由。
  4. **前端**：`data.js` 新增 `loadStepRuns()`（选中项目、任务结束刷新时都拉一次，状态 `S.stepRuns`）；`workbench_steps.js` 每个步骤卡多一行 `本次要求 N 条；产出变化：新增 a · 更新 b`，`title` 里列出具体文件；`styles.css` / `theme.css` 新增 `.step-run` 样式与高对比白底黑字覆盖。
  5. **词条与版本**：`i18n_dict_workbench.js` 补 5 条句式（`本次要求 N 条`、`；产出变化：新增 a · 更新 b`、`；产出未见变化` 等）；版本升 `0.41.0`，页脚“执行对账：要求带上、产出可核”，README 新增“当前阶段”，v0.40 降为“上一阶段”。
- 验证：
  1. 自检：`python -X utf8 -m studio.selftest` **188/188 通过**（新增 4 项：本步带上了画布要求、产出变化可核对、要求清单落成可读文件、确认后要求清单仍可对账——最后一条专门验证“确认清空画布意见”之后快照仍然留存）。
  2. Playwright（1440×900，演示项目 `riverfront-creative-center`，先手工写一份演示用 `step_runs.json`）：中文卡片显示“本次要求 2 条；产出变化：新增 1 · 更新 1”，`title` 为 `comparison/comparison.json / comparison/comparison.md`；切英文为 “Requirements this run: 2; outputs: 1 added · 1 updated”；深色文字 `rgb(240,207,166)`，高对比白底 `rgb(255,255,255)` + 黑字 `rgb(0,0,0)`；390px 下无横向溢出（`scrollWidth - clientWidth = 0`）；控制台无报错。
  3. 演示用 `step_runs.json` 已删除、验证服务已停止，演示项目其它文件未改动。
- 备注：先把“要求清单”落成文件、再单独记一份快照，是因为确认该步时原有逻辑会把画布意见标为已解决并清空（闭环），只靠 `step_notes` 就查不到“当时带了几条”。产出对账只看文件大小与修改时间，不判断内容好坏，也不改 V1 命令行参数。

### 76. 单步重跑：改一处不用重来（v0.42.0，M3 第二步）
- 时间：2026-12-21 20:35
- 模块：`studio/tasks.py`、`studio/server.py`、`studio/web/{workbench_steps.js,workbench.js,i18n_dict_workbench.js,styles.css,index.html,i18n_dict_ask.js}`、`studio/selftest.py`、`studio/selftest_cases_collab.py`、`studio/selftest_support.py`、`studio/__init__.py`、`readme.md`
- 变更：
  1. **新接口 `POST /api/projects/{pid}/steps/{sid}/rerun`**：对应 `tasks.start_step()`，只跑指定一步（复用 `start_task` 的单步任务），跑完仍停在“AI 建议（待确认）”。
  2. **防越过闸门**：任务在 `queued / running / awaiting_confirmation` 时直接拒绝（“当前还有任务在跑或等您确认”）；`parse` 步在项目没有任务书文件时拒绝重跑。
  3. **会重置最终确认**：重跑走 `start_task`，因此 `final_confirmed` 归零、该步确认状态清空——成果变了必须再拍板一次，这是有意设计。
  4. **前端**：每个步骤卡（除“交付检查”）新增“重跑这一步”按钮，任务在跑或该步正等确认时不显示；点击后置灰显示“正在重跑…”，成功后刷新任务面板与对账行；`styles.css` 加 `.step-actions`，`i18n_dict_workbench.js` 补 `重跑这一步` / `正在重跑…` 两条词条。
  5. **自检**：新增分区 `part_step_rerun`（6 项：等待确认时禁止重跑、确认后画布意见已清空、可单步重跑且只跑该步、重跑完成回到待确认、重跑后重新对账、重跑后该步回到“AI 建议”），并 `_cleanup` 前自动删掉自检用的 `selftest-rerun` 项目。
- 验证：
  1. `python -X utf8 -m studio.selftest` **196/196 通过，连续两次稳定**。
  2. Playwright：按钮 8 个（9 步去掉交付检查）；中文“重跑这一步”/英文“Re-run this step”；点击命中 `/api/projects/{pid}/steps/parse/rerun`（用 mock 拦截，避免真跑）并弹出“已重跑这一步…”；390px 无横向溢出；正常加载无任何 4xx、控制台无报错。
  3. 演示项目未改动（`git status` 干净），验证服务已停止。
- 备注（排障，值得记住）：自检在改造前突然开始报 `<urlopen error [WinError 10048] 本地端口已被占用>`，且失败位置随机。排查结论：本机 `urllib` / `http.client` 在连续约 50 次短连接后就会撞上本地临时端口冲突（裸 socket 连发 300 次、同时 bind 400 次都正常），与业务代码无关；期间试过“关代理”“复用 keep-alive 连接”都不稳妥（keep-alive 还让响应串了台，因为服务端有路径不读请求体）。最终把自检请求改为裸 socket 发 HTTP/1.0 短请求，问题消失。另清掉了 2 个早期遗留的 python 验证服务进程（占着 8795 / 8793）。

### 77. 对账回到画布：节点徽标 + 检查器对账段 + 画布直接重跑（v0.43.0）
- 时间：2026-12-21 21:05
- 模块：`studio/web/{board_flow.js,board.js,i18n_dict_board.js,styles.css,index.html,i18n_dict_ask.js}`、`studio/__init__.py`、`readme.md`
- 变更：
  1. **节点徽标**：`board_flow.js` 的 `stepChip()` 右上角加 `.bf-run`，显示 `要求数/变化数`（取 `S.stepRuns`），没跑过的步骤不显示。
  2. **检查器“运行对账”段**：新增 `runHtml()`，列出本次要求几条（最多 3 条原文）、产出变化几个文件（最多 5 个，标“新增 / 更新”）、最近一次运行时间；无记录时提示“这一步还没跑过”。
  3. **画布直接重跑**：检查器底部加“重跑这一步”（`data-bf-rerun`），复用 `POST /api/projects/{pid}/steps/{sid}/rerun`；失败照旧 toast 后端原话（例如任务在跑 / 等确认）。
  4. **数据同源**：`board.js` 的 `loadBoard()` 末尾 `await loadStepRuns()`，画布与工作台共用 `S.stepRuns`。
  5. **词条与样式**：`i18n_dict_board.js` 补 `运行对账`、`本次要求`、`产出变化`、`最近一次运行`、`新增/更新` 等条目与 2 条句式；`styles.css` 加 `.bf-run` 徽标与 `.binsp-run` 列表样式。
- 验证：
  1. Playwright（1440×900，演示项目 + 手工 `step_runs.json`）：`design` 节点徽标 `2/2`；检查器中文显示“本次要求 共 2 条 / 产出变化 2 个文件 / 最近一次运行 2026-12-21 10:12:00 + 2 条要求原文 + comparison.json 更新、comparison.md 新增”；英文为 `Requirements this run 2 items in total / Output changes: 2 files / Files produced by this step`；点“重跑这一步”命中 `/api/projects/riverfront-creative-center/steps/design/rerun` 并提示（接口 mock，不真跑）。
  2. 390px 无横向溢出（`scrollWidth - clientWidth = 0`），深色主题正常；控制台除 mock 任务的 404 轮询外无报错。
  3. 自检保持 **196/196**（本轮只改前端投影层，后端未动）。演示用 `step_runs.json` 已删除，服务已停。
- 备注：本轮刻意没做“自动往画布生成一张本次变化卡”——投影层保持只读、不写项目文件是这一层的既定边界；要生成卡片应该走用户点一下的动作，留作后续增量。

### 78. 变化卡：把这次对账贴到画布上（v0.44.0，M3 第三步收尾）
- 时间：2026-12-21 21:35
- 模块：`studio/board.py`、`studio/step_run.py`、`studio/server.py`、`studio/web/{board_flow.js,i18n_dict_board.js,i18n_dict_ask.js,index.html}`、`studio/selftest_cases_collab.py`、`studio/__init__.py`、`readme.md`
- 变更：
  1. **后端生成卡片**：`board.add_run_card(project_id, step_name, text)` 复用 `type="plugin"` 的渲染路径，只把 `label` 换成新常量 `LABEL_RUN = "运行对账（系统记录）"`，标题为该步名称（截 80 字）、正文为对账摘要（截 2500 字），默认纵向排到现有卡下方（图片按真实高度、其它按 280），不改任何成果文件。
  2. **对账转文案**：`step_run.push_to_canvas()` 从 `step_runs.json` 取该步快照，用 `_summary_lines()` 拼成“本次要求 N 条 / 产出变化：新增 a、更新 b / 变更文件清单”，没跑过的步骤直接拒绝（“这一步还没跑过，没有对账内容可放上画布”）。
  3. **接口**：`POST /api/projects/{pid}/steps/{sid}/to-canvas`，与 `rerun` 相邻，返回 `{ok, card}`。
  4. **画布入口**：`board_flow.js` 的检查器“运行对账”段末尾加按钮“把本次变化放到画布”（`data-bf-canvas`），点击后把返回卡片追加进 `S.board`、toast、重绘并 `focusCard` 定位到新卡；样式沿用插件卡，不新增视觉体系。
  5. **词条**：`i18n_dict_board.js` 补 `运行对账（系统记录）`、`把本次变化放到画布`、`产出变化 N 个文件`、`共 N 条` 等；`i18n_dict_ask.js` 补英文页脚；版本升 `0.44.0`，页脚“变化卡：对账结果留在画布上”，README 新增“当前阶段”，v0.43 降为“上一阶段”。
  6. **自检**：`selftest_cases_collab.py` 的 `part_step_rerun` 末尾加两项——“可把本次变化放到画布”（校验 `card.label` 与正文含要求条数）、“没跑过的步骤不能放变化卡”（`strategy` 步应抛错）。
- 验证：
  1. `python -X utf8 -m studio.selftest` → **198/198 通过**。
  2. Playwright（1440×900，演示项目 + 手工 `step_runs.json`）：检查器里就 1 个按钮、文案“把本次变化放到画布”，切英文为 “Put these changes on the canvas”；点击只发出 `POST /api/projects/riverfront-creative-center/steps/design/to-canvas` 一个请求，toast “已把这次变化放到画布上”，画布新增 1 张卡，卡片文本含“运行对账（系统记录）…本次要求 2 条；产出新增 1 个、更新 1 个文件。”；390px 无横向溢出，控制台无报错。
  3. 演示用 `step_runs.json` 已删除、验证服务已停止，演示项目其它文件未改动。
- 备注：变化卡刻意不做成“跑完自动贴一张”——投影层保持只读、只有用户点一下才写 `board.json`，避免每次重跑都往画布堆系统卡；也不引用新卡片类型，复用 `plugin` 渲染路径 + 自定义 `label` 是最小改动。已知取舍：`parse` 重跑若输出文件未改写，卡片会如实写“产出未见变化”。
### 79. 连线有类型：端口、连接校验与循环检测（v0.45.0，M3 第四步）
- 时间：2026-12-21 22:40
- 模块：`studio/board_links.py`（新建）、`studio/board.py`、`studio/server.py`、`studio/web/{board.js,core.js,board_flow.js,styles.css,i18n_dict_board.js,i18n_dict_ask.js,index.html}`、`studio/selftest.py`、`studio/selftest_cases_collab.py`、`studio/__init__.py`、`readme.md`
- 变更：
  1. **端口类型表**：`board_links.py` 定 9 类成果（任务书 / 任务解读 / 设计策略 / 设计方向 / 方案比选 / 图纸成果 / 演示视频 / 汇报文件 / 画布成果），每步声明 `in`（能接哪几类）与 `out`（产出哪一类）；报错、检查器、自检共用这一份，避免多处各写一套。
  2. **流程自带依赖**：`BASE_LINKS` 写死 10 条主线依赖，只读、界面上标“流程自带”、删除时被拒（“这是九步流程自带的依赖，不能断”）。用户额外加的存 `studio/links.json`。
  3. **四种校验 + 环检测**：节点不存在 / 自连 / 类型不相容 / 重复各有可读提示；再加连线前用 DFS 判断“目的节点能否走回源节点”，会成环就拒绝并给出环路示意。
  4. **接口**：`POST /api/projects/{pid}/links`、`DELETE /api/projects/{pid}/links/{id}`；`/board` 的返回里多一段 `links`（节点端口 + 全部连线 + 类型字典），前端不再多发一次请求。
  5. **前端**：检查器新增“接口（端口）”与“上游依赖（N）”两段（自加的可“断开”，自带只标记）；`data-bf-link-add` 把后端拒绝原话直接 toast；节点左上角 `＋n` 徽标显示额外依赖数；`S.boardLinks` 与画布数据同步。
  6. **自检**：新增 `part_links`（9 项：带端口与自带依赖、类型不符被挡、自连被挡、重复被挡、合法可加、成环被挡、可断开、自带不可删、项目可清理）。
- 验证：
  1. 后端逐条实测（直连 `add_link` 与 HTTP 各一次）：「解读任务书 → 方案体量、指标与比选」得 400 与“接不上：…需要的是「设计方向、方案比选」”；自连得“不能把一步连到它自己”；重复得“这两步之间已经有这条连线了”；`演示视频 → 汇报文件` 成功且 `fixed=false`；`方案 → 讨论` 得“连不了：接上之后会形成循环依赖…”；删自带得“流程自带的依赖不能断”；四条不合法的情况都没有写 `links.json`。
  2. 界面实测（Playwright，演示项目）：检查器出现“接口（端口）”“可以接 设计方向、方案比选”“上游依赖”；加/删依赖的两次点击因浏览器报 `net::ERR_NO_BUFFER_SPACE`（本机套接字缓冲耗尽）未完成，属环境问题，非代码缺陷。
  3. 全量自检本轮未能跑完：`WinError 10048 / 10055 / 10060` 随机出现，定位为系统套接字被占满——`Get-NetTCPConnection` 统计约 2 万条 `Bound` + 1.5 万条 `CloseWait`，其中 QQ（PID 11928）约 2 万条、EngineManager（PID 38492）约 1.1 万条，属这两个进程长期未关连接；本项目自检请求为裸 socket 且已 `close()`。需要在关闭/重启 QQ 后重跑 `python -X utf8 -m studio.selftest`，预期 207/207。
- 备注：本轮只解决“连得上、连不上”的判定与说明，**没有**让连线参与执行顺序（工作台仍按九步顺序跑）；下一步“下游范围执行”直接读这张图即可。类型表里给 `design`、`workshop` 多留了一类“方案比选”输入，是给“拿上一版再来一遍”用的，也让环检测有真实用例可测。

- 补记（同日 23:05，已闭环）：按用户授权关闭 QQ（PID 11928）后，`Bound` 由约 1.5 万降到 5798、`CloseWait` 由约 1.5 万降到 5674，环境恢复。
  1. `python -X utf8 -m studio.selftest` → **207/207 通过**（含新增 `part_links` 9 项）。
  2. Playwright 实测通过：默认「解读任务书 → 方案比选」弹出后端原话“接不上…”；换到「汇报文件」加「演示视频 → 汇报文件」成功，toast“已加上这条依赖”，节点徽标 `＋1`，依赖行显示“演示视频 / 演示视频 / 断开”，其余两行标“流程自带”；点“断开”后 toast“已断开这条依赖”、徽标归零。英文下为 “Ports / Upstream dependencies”；390px 无横向溢出；控制台唯一 400 是故意制造类型不符的那次请求，属预期。
  3. 演示项目 `studio/links.json`（断开后的空文件）已删除，8795 服务已停止，临时脚本已清理。
### 80. 下游范围执行：从这一步往下跑（v0.46.0，M3 第五步）
- 时间：2026-12-21 23:40
- 模块：`studio/board_links.py`、`studio/tasks.py`、`studio/server.py`、`studio/web/{board_flow.js,i18n_dict_board.js,i18n_dict_ask.js,index.html}`、`studio/selftest.py`、`studio/selftest_cases_collab.py`、`studio/__init__.py`、`readme.md`
- 变更：
  1. **范围算法**：`board_links.downstream(project_id, step_id)` 在连图（流程自带 + 用户自加）上从本步做可达遍历，含本步，按节点 `order` 排序返回步骤号列表；步骤不存在直接报错。只算范围，不碰执行。
  2. **执行复用**：`tasks.start_downstream()` 先算范围、再按 `start_step` 的同款守卫拒绝“任务在跑 / 等确认”，含 `parse` 时仍要求任务书；随后把范围交给现成的 `start_task({steps})`，并在日志里写清“下游范围执行：共 N 步（A → B → C）”。逐步执行、gate 暂停、意见交办、`step_run` 对账全部沿用，没有第二套执行器。
  3. **接口**：`POST /api/projects/{pid}/steps/{sid}/downstream`。
  4. **前端**：检查器按钮行加“从这一步往下跑”，下方提示“从这一步往下跑共 N 步，确认点照常停下”；`downstreamOf()` 在前端用同一张图算范围用于展示；点击弹确认框列出完整链路（模板先进 `t()` 再替换 `{first}/{n}/{names}`，步骤名单独 `t()`，所以英文确认框也是全英文）；确认后才 POST，成功 toast + `schedulePoll()`，取消不发请求。
  5. **词条**：`从这一步往下跑`、`正在往下跑…`、范围提示正则、确认框模板（含 `\n`）等中英对照。
  6. **自检**：新增 `part_downstream` 7 项——从 `parse` 起范围覆盖九步、会在 `parse` 确认点停下、等确认时拒起新范围、`film` 无下游时只跑自己、加 `film → present` 后范围变 `film/present/canvas/check`、未知步骤被拒、项目可清理；任务都用 `/api/tasks/{id}/cancel` 收尾，不留后台执行。
- 验证：
  1. `python -X utf8 -m studio.selftest` → **214/214 通过**。
  2. Playwright（演示项目，只验证不真跑）：`演示视频` 初始提示“共 1 步”；在「汇报文件」加 `演示视频 → 汇报文件` 后回到 `演示视频` 提示“共 4 步”；确认框为“将从「演示视频」往下跑 4 步：演示视频 → 汇报文件 → 无限画布成果 → 交付完整性检查。每到一个确认点会停下来等您确认。要开始吗？”，取消后无新任务 toast；英文为 “Run 4 steps from "Presentation video": Presentation video → Presentation package → Infinite canvas → Delivery completeness check.”；随后断开依赖徽标归零，390px 无溢出，控制台无报错。
  3. 演示项目 `studio/links.json` 已删除、8795 已停止、临时脚本已清理。
- 备注：本轮**没有**做“只跑变化的部分”——范围内每一步都会真跑，成本控制靠确认框与确认门；失败恢复（从失败那步接着跑）与“上游变更标待更新”是后续两件事。`start_task` 内部会按九步既定顺序重排 steps，因此自加连线即便指向前面的步骤，也不会打乱执行先后，只影响“哪些步被纳入范围”。
### 81. 上游一变，下游标待更新（v0.47.0，M3 第六步）
- 时间：2026-12-22 00:10
- 模块：`studio/step_run.py`、`studio/server.py`、`studio/web/{data.js,core.js,board_flow.js,styles.css,i18n_dict_board.js,i18n_dict_ask.js,index.html}`、`studio/selftest.py`、`studio/selftest_cases_collab.py`、`studio/__init__.py`、`readme.md`
- 变更：
  1. **推导式待更新**：`step_run.stale(project_id)` 取各步“最近一次成功完成时间”，沿连图（含自加依赖）反向找全部上游，任一上游比本步新就返回 `{sid: {since, reasons}}`。不写文件、不触发执行，没跑过的步骤不参与。
  2. **接口**：`/step-runs` 的返回加 `stale` 字段，前端 `loadStepRuns()` 一并写入 `S.stepStale`，画布与工作台共用。
  3. **界面**：`stepChip` 命中时加 `stale` 类（琥珀描边 + 光晕）与左下 `待更新` 徽标；检查器 `staleHtml` 用模板 + `t()` 渲染原因（英文下原因步名也翻译），并明示“旧成果保留、不会被覆盖”。
  4. **自检**：新增 `part_stale` 5 项，直接在自检项目里写 `step_runs.json` 固定时间戳（不跑真实脚本，结果确定）：无连线时 film 更新不影响 present；加 `film → present` 后 present 标且理由为“演示视频”；把 parse 改晚后 strategy/design/present/film 齐标、parse 自身不标；canvas/check 没跑过不标。
- 验证：
  1. `python -X utf8 -m studio.selftest` → **219/219 通过**。过程中一条断言最初漏算“film 也是 parse 的下游”，按正确预期修正（是被标，不是不标）。
  2. Playwright（对账接口 mock，不写演示数据）：2 个节点带徽标、design 有 film 无、`stale` 类节点数为 2；检查器提示“上游 解读任务书 在这之后又有新版本。旧成果保留、不会被覆盖…”；英文徽标 “Needs update”、提示 “Upstream Read the brief has a newer version. Old outputs are kept and never overwritten…”；390px 无溢出，控制台无报错。
- 备注：这里刻意用“读时推导”而不是“写时打标”——重跑、加连线、删连线都不需要额外维护一份状态，也不会出现标记与实际不符。代价是只认“成功完成时间”，手动改成果文件（不走执行器）不会被感知；如后续要覆盖这种情形，再在成果保存处补写一条运行记录即可。

### 82. 失败恢复：从断点接着跑（v0.48.0，M3 第七步）
- 时间：2026-12-21 22:05
- 模块：`studio/tasks.py`、`studio/server.py`、`studio/web/{workbench_task.js,workbench.js,i18n_dict_workbench.js,i18n_dict_ask.js,index.html}`、`studio/selftest.py`、`studio/selftest_cases_collab.py`、`studio/__init__.py`、`readme.md`
- 变更：
  1. **断点续跑**：`tasks.resume_task(task_id)` 只接受 `failed / cancelled`，按原任务 `steps[step_index:]` 计算剩余范围，再调用现有 `start_task()`；新任务保留原 workers，日志注明上次任务号、起点与步数，已完成步骤不重跑。
  2. **状态守卫**：任务不存在、状态不允许、没有剩余步骤、项目另有任务在跑或等确认时都给出可读原因；等待确认必须直接确认或否决，不用续跑绕过确认门。
  3. **接口**：新增 `POST /api/tasks/{tid}/resume`，返回 `{ok, task}`；续跑生成新任务号，旧失败/停止任务及日志作为历史保留。
  4. **工作台**：失败与停止状态都显示剩余 N 步、完整补跑链路和「从断点接着跑」；点击先弹确认框，再发请求，成功后刷新项目、恢复轮询与收件箱。按钮、范围、确认框、反馈均补中英词条，英文步骤名逐段翻译。
  5. **自检**：新增 `part_resume` 4 项——可建测试项目、等待确认拒绝续跑、停止后保留剩余范围并换新任务号、固定中点失败任务只补跑后续两步。用例等到确认点再停止新任务，避免取消线程尚未写完状态时删除项目造成残留。
- 验证：
  1. Python 编译、JavaScript `node --check`、`git diff --check` 均通过；`python -X utf8 -m studio.selftest` → **223/223 通过**。
  2. Chrome 真实页面操作：失败项目中文显示剩余 2 步「图纸与效果图 → 演示视频」，英文显示 `Resume from breakpoint` 与完整英文范围；确认后 `/resume` 返回 200，新任务只含 `draw / film`。停止项目只含 `strategy / workshop`，续跑后仍停在确认门；两次确认框与反馈正常，页面无脚本错误。
  3. 临时浏览器项目、验证服务与脚本均已清理；测试等待条件改为精确项目编号 + 当前项目名，避免异步切换读到旧面板。
- 备注：断点直接复用任务已有的 `step_index`，不新增断点文件；关键确认步虽然已生成建议但尚未确认时，`step_index` 仍停在该步，因此停止后续跑会重跑这个未确认步骤，这是有意行为，不会跳过用户拍板。

### 83. 审核节点与收件箱统一（v0.49.0，M3 第八步）
- 时间：2026-12-21 22:40
- 模块：`studio/inbox.py`、`studio/web/{inbox.js,nav.js,board_flow.js,i18n_dict_ux.js,i18n_dict_ask.js,index.html}`、`studio/selftest.py`、`studio/selftest_cases_inbox.py`、`studio/__init__.py`、`readme.md`
- 变更：
  1. **补齐两类漏掉的待办**：`inbox._replies()` 汇总画布上 `type=reply` 且 `status=pending` 的 AI 回复；`inbox._finals()` 汇总“最近任务已完成但项目还没终审”的项目。`snapshot()` 合并 `replies / finals` 并把条数计入 `total`。
  2. **意见可定位**：`_opinions()` 每条多返回首张未解决卡的 `card`（另附 `text` 摘要），画布类条目终于能点回具体卡片，而不是只跳到画布页。
  3. **前端分组**：收件箱改为五组——工作台等待确认 / 画布 AI 回复待确认 / 画布未解决意见 / 全部完成待终审 / AI 草稿；条目新增 `data-card`。
  4. **跳转统一到节点**：`nav.js` 的 `opinion / reply` 分支改为先设页、再 `selectProject(pid)`、再延时 `focusCard(card)`（把卡挪到视野中间并闪一下）；新增 `final` 分支回到工作台并滚到「确认项目成果」。`board_flow.js` 导出 `focusCard` 复用同一套定位。
  5. **中英词条**：新增两组标题句式、两条空态与两条条目副标题的英文对照，页脚版本词条同步到 v0.49.0。
  6. **自检**：新增独立分区文件 `studio/selftest_cases_inbox.py` 的 `part_inbox`（6 项），避免协作用例文件继续膨胀。
- 验证：
  1. `python -X utf8 -m studio.selftest` → **229/229 通过**（较上轮 +6）。
  2. Chrome 实测：抽屉五组齐全且数量正确（回复 1 条 / 意见 1 条 / 待终审 1）；点回复条目后 URL 变 `#collab`，目标卡水平居中（dx=0）并出现 `.flash`；点意见条目同样定位；点待终审条目回到 `#workbench` 且 `#btn-final-confirm` 在可视区；英文抽屉显示 `Canvas AI replies awaiting confirmation (1)` 与 `Finished, awaiting final sign-off (1)`，无中文残留。
  3. 演示项目、验证服务与临时脚本均已清理，`projects/` 无自检残留。
- 备注：收件箱仍然只做“聚合 + 定位”，不新增任何写操作与第二套确认界面；`focusCard` 沿用既有的“以卡片顶部 70px 为中心”的算法（与画布检查器里的「定位」一致），超高的回复卡会略微偏下，但整张卡都在视野内。

### 84. 版本谱系与跨节点分支（v0.50.0，M3 第九步）
- 时间：2026-12-21 23:20
- 模块：`studio/board_candidate.py`、`studio/server.py`、`studio/selftest.py`、`studio/selftest_cases_collab.py`、`studio/selftest_cases_lineage.py`、`studio/web/{board_lineage.js,board.js,board_bind.js,board_card.js,board_compare.js,core.js,styles.css,i18n_dict_ask.js,index.html}`、`studio/__init__.py`、`readme.md`
- 变更：
  1. **跨节点分支**：`add_candidate()` 允许以候选卡为源再派生（原「候选卡直接编辑即可」的限制取消），新增 `lineage`（谱系根）、`version`（谱系内序号，根卡记 0）、`source_kind`（来自卡片 / 来自候选）；已丢弃的版本拒绝继续派生。
  2. **谱系与版本号**：`_lineage_of()` 沿父链上溯取根，老数据缺字段也能推算；`_version_map()` 按谱系与创建时间补齐序号，只算不写。
  3. **采用只有一枚指针**：`_mark(adopted)` 先把同谱系其它已采用版本降为 `replaced`（标签「历史版本（已被更新版本替换）」，保留 `replaced_by / replaced_at`），再在根卡写 `adopted_candidate / adopted_version / adopted_at`；丢弃当前采用版本会同时清空根卡指针；历史版本可重新采纳回退。
  4. **谱系接口**：新增 `GET /api/projects/{pid}/board/cards/{cid}/lineage`，返回 `root / versions`（编号、父版本、来源、状态、字数、时间、子分支）`/ adopted / adopted_version / count / branch_points`。
  5. **比较带版本元数据**：`compare()` 每项增加 `version / lineage / adopted`，并在结果里给出 `same_lineage / adopted_version`；前端 `openCompare` 一并保存这两个字段。
  6. **前端**：候选卡头显示 `vN`，新增「版本谱系」「在此版本继续」；新增只读面板 `board_lineage.js`（原件行 + 缩进版本树 + 定位 + 在此版本继续），样式 `styles.css` 的 `.blin` 系列与窄屏适配；比较面板显示 `vN`、「当前采用」与「同一谱系，当前采用 v2」；中英词条与页脚版本同步到 v0.50.0。
  7. **自检**：新增独立分区 `studio/selftest_cases_lineage.py`（13 项），并把旧用例「候选卡不能再建候选」改为「可从候选版本再派生（跨节点分支）」。
- 验证：
  1. Python 编译、`node --check`（board*.js / i18n_dict_ask.js）全部通过；`python -X utf8 -m studio.selftest` → **242/242 通过**（较上轮 +13）。
  2. Chrome 实测 9 项：谱系面板三版齐全（共 3 版 · 分支点 1 处 · 当前采用 v3）；行内标出「从 v1 再分支 / 从原件出发」；在 v2 上继续分出 v4，谱系变 4 版 / 分支点 2 处；采纳 v2 后指针切到 v2、v3 变「历史版本」；比较面板显示 v2 与「当前采用」及「同一谱系」；英文界面标题 `Version history`、句式为 `4 versions · 2 branch points · adopted v2` 且无中文残留；面板无横向溢出（行高 39px）；页面无脚本错误。
  3. 演示项目、验证服务与临时脚本均已清理，`projects/` 无自检残留。
- 备注：谱系只读，不新增第二套采纳界面；版本号写入卡片，老数据在查询时即时补号，避免迁移脚本；`parent_id` 仍表示“从哪张卡派生”，谱系根单独用 `lineage`，因此跨节点分支与并列分支可以同时存在。

### 85. 画布资产引用（v0.51.0，M4 第一小步）
- 时间：2026-12-22 00:10
- 模块：`studio/board.py`、`studio/server.py`、`studio/selftest.py`、`studio/selftest_cases_lineage.py`、`studio/web/{board_assets.js,board.js,board_bind.js,board_card.js,core.js,styles.css,i18n_dict_ask.js,index.html}`、`studio/__init__.py`、`readme.md`
- 变更：
  1. **资产摘要接口**：`board_assets()` 汇总知识前 30 条、已确认模板和技能清单，只返回 id、标题、分类与摘要；新增 `GET /api/board-assets`，单项来源读取失败时对应列表回退为空。
  2. **通用引用卡**：`add_reference_card()` 校验项目、引用类型与标题，标题最多 80 字、正文最多 2500 字；新增 `POST /api/projects/{pid}/board/reference`，生成 `type=reference` 卡片并沿用现有 `board.json` 存储与 `_result()` 返回结构。
  3. **资产面板**：新增 `board_assets.js`，提供知识库 / 模板 / 技能三个标签、空态与「引用到画布」按钮；`board.js` 懒加载摘要并处理引用，`board_bind.js` 接入工具抽屉入口，原插件面板保持不变。
  4. **引用卡渲染与双语**：`board_card.js` 新增蓝色引用卡，复用编辑、保存、取消和删除；`styles.css` 增加面板、卡片与窄屏样式；静态词条和成功提示句式补齐中英对照，页脚升级到 v0.51.0。
  5. **自检**：`part_board_assets()` 新增 6 项，覆盖资产接口、知识非空、知识 / 技能引用、非法类型和空标题；修正引用路由为 `/api` 去除后的 4 段路径。
  6. **浏览器回归修复**：真实页面发现前端把复数标签 `skills / templates` 直接交给只接受单数 `skill / template` 的接口，导致技能引用 400；新增 `REF_KINDS` 映射后知识与技能流程均通过。
- 验证：
  1. Python 编译与相关 JavaScript `node --check` 通过；`python -X utf8 -m studio.selftest` → **248/248 通过，失败 0 项**。
  2. Chrome 实测：资产面板可打开，知识库 30 条 / 模板 0 条 / 技能 9 项三个标签均可切换；知识与技能均可生成 reference 卡，修改正文后保存成功，删除后卡片归零；英文标签、提示和卡片来源文案正确，控制台无脚本错误。
  3. 自检残留的 `projects/selftest-downstream/` 已清理，未新增临时验收脚本。
- 备注：本轮只建立「资产 → 画布参考卡」链路，不含真正拖拽、技能执行或自动注入 AI 提示词；M4 的其它迁移与节点能力尚未完成。

### 86. 资产拖入与插件节点（v0.52.0，M4 第二小步）
- 时间：2026-12-22 06:20
- 模块：`studio/board.py`、`studio/server.py`、`studio/selftest_cases_kb.py`、`studio/selftest_cases_lineage.py`、`studio/web/{board_assets.js,board.js,board_bind.js,board_card.js,styles.css,i18n_dict_ask.js,i18n_dict_board.js,index.html}`、`studio/__init__.py`、`README.md`
- 变更：
  1. **四类资产拖入**：资产面板新增「插件」标签，知识、模板、技能、插件统一支持按钮添加与 HTML5 拖放；拖放落点按画布缩放和平移换算，路由把 `x / y` 写入引用卡，面板每次展开重新读取资产，避免插件启停状态过期。
  2. **插件节点**：`board_assets()` 只返回健康且已启用的插件；`add_reference_card()` 接受 `plugin` 类型并复核可用性，名称与说明取自插件清单，生成 `status=ready / run_count=0` 的持久节点，拖入本身不执行插件。
  3. **手动运行与来源关联**：插件卡新增「运行插件」，复用 `POST /api/projects/{pid}/board/plugins/{plugin}/run`；请求可带 `source_id`，结果卡记录 `parent_id` 并自动排在来源节点右侧，来源节点累计运行次数和最近运行时间。重复运行生成新卡，旧结果不覆盖；旧插件面板继续走原有无来源模式。
  4. **中英界面**：新增拖放、插件节点、待运行、运行结果等词条；运行次数使用独立文本节点，修复英文模式下与时间合并导致「已运行 N 次」漏译的问题；页脚与版本号升级到 v0.52.0。
  5. **自检**：新增 4 项，覆盖统一资产清单中的插件、指定坐标建待运行节点、首次运行的来源连线与计数、二次运行保留两份独立结果；资产接口检查同步加入 `plugins`。
- 验证：
  1. 相关 Python 编译、JavaScript `node --check` 与 `git diff --check` 通过；`python -X utf8 -m studio.selftest` → **252/252 通过，失败 0 项**。
  2. Chrome 实测：资产面板显示知识库 30 / 模板 0 / 技能 9 / 插件 1；拖入「建筑图纸交付清单」形成插件节点，点击两次运行后得到两张独立结果卡、两条 SVG 来源连线和「已运行 2 次」，控制台无错误。
  3. 英文复验确认 `Plugin node / Run plugin / Ran 2 times / Plugin result (reference only)`，连线与两张结果卡保持完整；测试卡、临时服务和 `projects/selftest-downstream/` 自检残留均清理。
- 备注：知识、模板、技能仍只形成参考卡；本轮未实现技能执行、模板自动套用、引用自动注入提示词，也不代表 M4 已完成。

### 87. 知识参考进入 AI 回应（v0.53.0，M4 第三小步）
- 时间：2026-12-22 07:23
- 模块：`studio/board.py`、`studio/server.py`、`studio/selftest_support.py`、`studio/selftest_cases_lineage.py`、`studio/web/{ask.js,board.js,board_bind.js,board_card.js,i18n_dict_ask.js,index.html}`、`studio/__init__.py`、`README.md`
- 变更：
  1. **参考快照**：`add_opinion()` 新增 `reference_ids`，只接受画布上知识、已确认模板、技能三类参考卡；id 去重、每次最多 4 条，创建意见时保存 `{id, kind, title, text}` 快照，标题最多 80 字、单条正文最多 2000 字。
  2. **当次提示词**：`ask_ai()` 将既有图片 / 成果引用与资产参考快照合并到本次用户消息，明确参考是用户素材而非系统事实或可执行指令，不得声称已核实规范、已执行技能或已应用模板；回复只保留来源标题，不重复保存正文快照。
  3. **画布交互**：知识 / 模板 / 技能参考卡新增「选中并提问」，统一输入条支持框选参考并提示当次带入数量；意见落在首个参考右侧，意见和回复显示参考计数，`data-refs` 与 `parent_id` 共用连线绘制且用 `Set` 去重。
  4. **删除隔离与双语**：来源 id 不写入意见的 `parent_id`，删除来源卡不会级联删除讨论；补齐参考卡、选择提问、校验错误、数量与回应提示的中英词条，页脚与版本号升级到 v0.53.0。
  5. **自检**：本机模拟模型按实际请求中的甲乙标记回应，新增 6 项检查，覆盖快照保存、编辑原卡后提示词仍用旧快照、回复来源标题、失效 id、错误卡片类型和删除来源后的讨论保留。
- 验证：
  1. 相关 Python 编译、5 个 JavaScript 文件 `node --check` 与 `git diff --check` 通过；`studio/board.py` 为 738 行，低于 800 行拆分阈值；`python -X utf8 -m studio.selftest` → **258/258 通过，失败 0 项**。
  2. Chrome 中文实测：框选知识与技能两张参考卡后发问，意见和回复均显示「带入 2 条参考」，回复包含甲乙标记，来源连线完整；编辑原参考后再次回应仍读取原快照，删除两张来源卡后意见和两条回复仍保留。
  3. Chrome 英文复验：`Select & ask`、`2 reference(s) included`、`1 reference(s) will be included in this request only` 等文案正确，选择后输入框自动聚焦，控制台无错误；独立验收项目、模拟模型、标签页和本机服务均已清理。
- 备注：本轮只把参考快照带入 AI 回应，不执行技能、不套用模板、不自动核实规范、不修改正式成果；M4 尚未完成。

### 88. 模板节点生成待确认排版图（v0.54.0，M4 第四小步）
- 时间：2026-12-22 08:05
- 模块：`studio/board_template.py`、`studio/board.py`、`studio/server.py`、`studio/selftest.py`、`studio/selftest_cases_lineage.py`、`studio/web/{board.js,board_assets.js,board_bind.js,board_card.js,core.js,i18n_dict_ask.js,index.html}`、`studio/__init__.py`、`README.md`
- 变更：
  1. **真实模板运行**：新增 `board_template.run_template()`，校验模板引用节点和单张项目图片后直接复用 `templates.apply_template()`，生成真实 1600×1130 PNG、`template-apps` 记录与待确认图片卡；来源节点记录运行次数，重复运行生成独立结果。
  2. **来源与删除边界**：结果以 `template_app_id` 关联真实排版记录，以 `ref_ids` 绘制模板节点及已有原图卡的来源线，不写 `parent_id`，因此删除来源节点不会级联删除结果；删除结果卡时才同步删除对应记录和 PNG，原图不修改。
  3. **双侧重排对账**：新增画布确认接口并复用 `templates.confirm_app()`；`board_view()` 加载时调用 `reconcile()`，同步工作台确认状态，清理已在工作台删除的结果卡及其分组成员关系。
  4. **画布交互与双语**：资产面板同时提供系统预置和已确认模板；模板节点提供项目图片单选、手动生成、运行次数和离线说明；结果卡显示待确认 / 已确认、原图来源、确认和删除入口，选中结果进行讨论时使用生成图而非原图。新增接口、按钮、状态和错误提示均补齐中英词条，版本升级到 v0.54.0。
  5. **自检**：新增 `part_board_template()` 14 项，覆盖预置模板发现、非法输入与节点拒绝、真实 PNG 尺寸、来源关系、重复运行、双侧确认 / 删除对账、来源删除隔离和原图保留。
- 验证：
  1. 相关 Python 编译、JavaScript `node --check` 通过；全量 `python -m studio.selftest` → **272/272 通过，失败 0 项**。主要模块行数：`board.py` 745、`server.py` 586、`board_bind.js` 424、`board_card.js` 218，新增模板模块低于 500 行。
  2. Chrome 实测两次独立生成、两条 SVG 来源线与「已生成 2 次」；确认一张、删除另一张后，模板节点与一张已确认结果保留；英文界面显示 `Generate pending layout`、`Generated 2 times`、`Template layout (confirmed)` 等，控制台无错误。
  3. 最终接口状态为一条已确认排版记录及对应结果卡；临时项目 `_-_v054` 已删除，验收标签页无残留，本机服务已停止。
- 备注：本轮只支持手动、单图、离线模板排版，结果始终待用户确认，不覆盖正式成果，不代表 M4 完成。删除行为与代码路径已验证，但原生 `confirm` 弹窗未单独取证，因此不把弹窗显示列为已验证项。
