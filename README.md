# KBITAI 工作区说明

本工作区已完成一套可复用的“建筑概念方案设计技能”，并用一个虚拟的“滨江创意文化中心”项目从头到尾跑通，形成可以直接用于汇报的完整示例成果。

> 换电脑继续开发：请先看 [交接说明](交接说明.md)。

## 当前阶段：M5 · 触屏手势、横屏与 120 卡性能（v0.76.0，2026-12-22）

> **English brief (v0.76.0)** — The last four §4.7 items were all "needs a real device" work, so this round started by measuring instead of guessing. A headless Chrome with touch emulation, a 390×844 phone viewport and 120 cards on the board showed three real problems: pinch-to-zoom did not exist at all, a one-finger drag on the canvas could never scroll the page (the canvas owns `touch-action:none` and covers most of the screen), and in landscape the canvas started at y=277 on a 390px-tall viewport. Fixes: two-finger pinch now scales between 0.4× and 2.2× anchored at the finger midpoint, two fingers also pan; on narrow screens a vertical one-finger drag scrolls the page (`window.scrollBy`) while a horizontal one pans the canvas, so both gestures coexist; the landscape layout compresses the header and toolbar (144px → 72px) and pins the canvas to `100vh - 168px`, bringing the canvas from y=277 to y=164 and fully on screen. Panning 120 cards runs at 60 fps with a 17 ms worst frame gap. 454 self-check cases pass.

§4.7 剩下这四项都是"得上真设备才知道"的事，所以先量再改。用 headless Chrome + 触摸模拟，390×844 手机视口、画布上放 120 张卡片，量出来三个真问题：

- **双指缩放根本不存在**：以前只有滚轮和工具栏按钮，手机上没法缩放。
- **画布把页面滚死了**：画布占了大半屏且是 `touch-action:none`，手指在画布上怎么滑都不翻页。
- **横屏画布进不了屏**：844×390 时画布顶端在 y=277，390 的高度里大半被页头与工具栏吃掉。

对应改动：

- **双指捏合缩放**：以两指中点为锚点在 0.4×–2.2× 之间缩放，双指同时移动也能平移画布；抬起一根手指，剩下那根接着平移，画面不会突然卡住（`board.js`）。
- **手势不再打架**：窄屏上单指**竖向**拖 → 用 `window.scrollBy` 翻页面、画布零位移；单指**横向**拖 → 只平移画布；**双指** → 缩放 + 自由移动。平移只跟按下那根手指（`pointerId`），不会被第二根手指带跑。
- **横屏专项**：新增 `(max-height:480px) and (orientation:landscape)` 一套——页头副标题收起、入口条与工具栏压扁、工具栏按钮单行横滑，画布高度 `calc(100vh - 168px)`。实测画布顶端 277 → 164、底边 386 ≤ 390，工具栏 144 → 72，一屏能看全画布。
- **发现的坑**：一开始把画布改成 `touch-action: pan-y` 让浏览器接管竖向滚动，结果**第二根手指的事件被浏览器吞掉**，捏合退化成平移（transform 从 `scale(1)` 变成 `translate(-60px)`）。所以画布必须保留 `touch-action:none`，滚动改成 JS 自己算。
- **120 卡性能实测**：桌面 1440×900 下卡片渲染 < 100ms（100ms 轮询粒度内全部到齐），连续拖动 60 帧：**60fps，最长帧间隔 17ms**，无需额外优化；卡片超过 80 张时画布顶部已有"图片滚动到位再加载"的提示。
- **引导补一行**：窄屏才显示的"手机：单指横拖移动画布 · 单指竖滑翻页面 · 双指捏合缩放"。
- **自检**：全量 **454/454 通过**（新增 9 项：捏合实现与锚点算法、竖滑翻页、横拖平移、只跟按下那根手指、画布保留 `touch-action:none`、横屏媒体查询、窄屏手势提示、多卡性能提示）。

## 上一阶段：M5 · 重跑前自动备份成果快照（v0.75.0，2026-12-22）

> **English brief (v0.75.0)** — Re-running a step overwrites its generated files, and until now the only protection was the override area for hand-edited outputs. This round adds an automatic snapshot: the moment a single-step re-run or a downstream run is confirmed, the files that step is about to regenerate are copied verbatim into `studio/rerun_snapshots/<timestamp>-<step>/`, together with a `meta.json` listing them. The re-run dialog now says how many files will be backed up, lists the most recent snapshot, and offers "restore that version", which copies the files back over the project and reloads the page. Snapshots are capped at five per step (oldest pruned automatically), restoring only touches the files recorded in the snapshot, and deleting a project removes its snapshots with it. The ordering matters: the copy happens before the task thread starts, so a snapshot can never capture freshly generated output. 445 self-check cases pass, and the dialog was verified in a real headless Chrome.

重跑会覆盖这一步的 AI 产出，以前只有"手改成果存在覆盖区"这一层保护。这轮补上动手前的那一步：**重跑之前先整份备份**，跑坏了随时能还原。

- **自动备份**：单步重跑与下游范围执行，在任务真正起跑**之前**把这一步现有成果文件复制到 `studio/rerun_snapshots/<时间戳>-<步骤>/`，同时写一份 `meta.json` 记录文件清单与大小。顺序很关键——先复制再起跑，否则可能抄到新生成的内容。
- **只备份该备份的**：文件清单取自技能声明的 outputs（如解读步骤只备份 `analysis/brief_analysis.*`），不碰用户的覆盖区、画布卡片和其它步骤。
- **弹层先说清**：重跑弹层新增一条"重跑开始前会先把这一步现有 N 个成果文件备份一份，跑完不满意可一键还原"；若已有旧快照，底部显示"上次重跑前的备份：时间 · N 个文件"，旁边就是「还原到那一版」。
- **一键还原**：还原只按快照记录的相对路径覆盖回去，不重新跑模型；接口 `POST /api/projects/{pid}/rerun-snapshots/{id}/restore`，非法编号或已清理的快照直接拒绝。
- **不占地**：同一步最多留 5 份，旧的自动删除；删项目时快照跟着一起清掉，不留残留（自检专门盯着这条）。
- **接口**：`GET /api/projects/{pid}/steps/{sid}/rerun-snapshots` 列出快照；重跑接口返回的 `task.snapshot` 直接带上本次备份信息；重跑弹层的 `rerun-impact` 增加 `backup.will_backup` 与 `backup.latest`。
- **自检**：全量 **445/445 通过**（新增 14 项：备份自动触发、随任务返回、日志写明、列表字段、整份还原内容一致、非法编号拒绝、最多留 5 份、无成果步骤不建空快照、删项目不留残留等）。
- **真实浏览器**：headless Chrome 点开重跑弹层，四条说明正确，底部显示"上次重跑前的备份：2026-12-22 11:52:42 · 2 个文件"与还原按钮；点「先不重跑」后弹层关闭、没有发出重跑请求。

## 上一阶段：M5 · 深色主题补齐与视觉规范（v0.74.0，2026-12-22）

> **English brief (v0.74.0)** — The three themes (light / dark / high-contrast) already shipped, but the components added in v0.70–v0.73 had been written after the theme layer, so they stayed light-on-dark. This round closes that gap and writes the rule down. The seven tokens that only existed in dark and high-contrast (`--soft`, `--field`, `--ink-2`, `--line-2`, `--warm-bg`, `--warm-line`, `--warm-ink`) are now declared in the light `:root` too, so all three layers expose the same names. Dark/high-contrast overrides were added for the merge panel rows, the asset panel, the lineage panel, the stale-source notice, the reference card head and the comparison dividers. A real headless Chrome audit then walked all eight pages in dark mode and scanned every element for backgrounds with luminance above 0.55: the only hit left is the custom logo tile, which is intentionally white. A new bilingual document — [视觉规范 / Visual Specification v1](docs/visual-spec-v1.html) — records colour tokens, type scale, spacing, radius, component rules, a three-theme parity table, measured contrast ratios and the don'ts. 432 self-check cases pass.

本轮把「深色主题」从"有开关、能用一半"收尾成"三种主题都完整"，并把规则写进文档。

- **先纠正一个说法**：深色与高对比并不是这轮才做——`theme.css` / `theme.js` 早就在，三态循环、记忆选择、切语言同步按钮文案都已可用（这轮用真实鼠标点三次复核过：浅色 → 深色 → 高对比 → 浅色，`--bg` 计算值依次为 `#f4f3ef → #0f161d → #ffffff`）。真正的问题是 **v0.70 之后新增的组件是在主题层之后才写的，暗色下会跳出一块惨白**。
- **补齐浅色令牌**：`--soft / --field / --ink-2 / --line-2 / --warm-bg / --warm-line / --warm-ink` 七项以前只在深色与高对比里定义，浅色下引用即失效（透明底），现已全部补进 `:root`，三套主题令牌名完全一致。
- **补暗色遗漏**：比较合并面板的三种行底（己方蓝 / AI 新稿暖黄 / 双方灰）与分隔线、资产面板（标签页、条目、拖拽提示）、版本谱系面板、来源过期提示、引用卡头、比较面板分隔线，全部改为跟随令牌。
- **同时补高对比**：改白底 + 黑边 + 去阴影，选中态用黑底白字。
- **真实浏览器量测**：headless Chrome 逐页切到深色，遍历全部元素挑出"背景亮度 > 0.55"的浅底——8 个页面只剩 Logo 白底块 1 处（自定义 Logo 有意保留白底），其余 0 处；再临时插入合并面板 / 资产面板 / 谱系面板 / 过期提示 / 参考卡 / 引导卡的同类结构，量三套主题的真实计算色，深色依次为 `#152a3d / #33260f / #232f3a`，高对比全部 `#ffffff` 或 `#000000`。
- **产出视觉规范**：[docs/visual-spec-v1.html](docs/visual-spec-v1.html)，一个文件里中英同页，含四原则、浅/深/高对比三套色板（带色块）、九级字号、间距圆角阴影、组件规则、三主题令牌对照表、实测对比度（浅色正文 14.49:1、深色正文 15.71:1、高对比 21:1）与八条禁止事项。
- **自检**：全量 **432/432 通过**（新增 11 项：两套变量都在、浅色七项令牌齐全、新组件有深色覆盖、同一批有高对比覆盖、画布分表零裸写颜色、首页按钮与主题表、三态循环与记忆键、切语言同步、规范文档存在且中英同在、文档含实测对比度）。

## 上一阶段：M5 · 重跑前先说清影响范围（v0.73.0，2026-12-22）

> **English brief (v0.73.0)** — Re-running a step used to fire immediately, with no word about what it would touch. Now both rerun entrances (the workbench step card and the canvas step inspector) first ask a read-only endpoint for the impact, then show a small dialog: which step re-runs, that only this step runs while other steps and confirmed results stay put, how many results you edited by hand live in the override area and will not be overwritten, how many canvas cards you edited, how many merged versions are kept, and how many candidates stay un-adopted. **Cancel sends no rerun request at all** — verified by recording every `fetch` in a headless Chrome session: cancel produced zero rerun calls, confirm produced exactly one `/steps/parse/rerun`. If a task is already running or waiting for confirmation, the dialog does not even open; you get the reason instead. All 421 self-check cases pass.

本轮把「重跑」从"点了就跑"改成"先说清会动什么，你自己决定"。

- **两个入口都拦一道**：工作台的步骤卡「重跑这一步」、画布步骤检查器里的重跑，都会先查影响范围再弹确认。
- **说清四件事**：① 只重跑这一步，其它步骤与已确认成果不动；② 你手动改过的成果有几项（它们存在覆盖区，重跑只重新生成原文件，不会冲掉你的版本）；③ 画布上你手改过的卡片几张、合并出来的版本几个，都不会被改动；④ 还有几个候选没被采纳，也不会被自动采纳。
- **取消就是什么都没发生**：点「先不重跑」不会发出任何重跑请求（走查里记录了全部网络请求，取消后重跑请求为 0，只有 1 次影响范围查询）。
- **任务在跑就不让点**：当前有任务在跑或等确认时，弹层不出现，直接把原因告诉你——和接口的拒绝原因保持一致。
- **只读**：影响范围接口不写任何文件，看完画布卡片数量不变（有自检项专门盯着这点）。
- **中英双语**：弹层文案、按钮都成对收录，切英文后是 *Before re-running …, here is the impact* / *Not now* / *Re-run this step*。
- **真实浏览器验证**：headless Chrome 真实鼠标点击——弹层出现（标题「重跑「解读任务书」前，先看清影响范围」+ 3 条清单 + 两个按钮）→ 取消后弹层关闭且 0 次重跑请求 → 再打开点确认，记录到且仅记录到 `/steps/parse/rerun`。
- **自检**：全量 **421/421 通过**（新增 10 项：接口可用、步骤名、保留数量字段齐全、拦住原因字段、只读不改画布、没的步骤被拒、两个入口都先问、弹层两个按钮、文案双语）。
- **边界**：本轮只做"提示 + 确认"，没有做「重跑前自动备份成果快照」；成果的历史回看沿用原有覆盖区历史，不是本轮新做的。

## 上一阶段：M5 · 新旧差异对比与合并（v0.72.0，2026-12-22）

> **English brief (v0.72.0)** — The missing half of "never overwrite my edits" is now in place: a *merge* step next to the existing side-by-side comparison. Open any two versions of a card, click **合并这两版**, and you get one row per line, tagged *shared / mine only / new only*. Your lines are ticked by default, the suggestion's extra lines are not, so the safe outcome costs zero clicks; **只留我的** resets to that state and **全选** takes everything from both. Confirming writes a **new** candidate version (`v1`, `v2`, …) and records both sources (`merged_from`) plus a note; the original card and both source versions keep their exact text, so nothing is destroyed and you can adopt, compare or merge again. Verified end to end in a headless Chrome session with real mouse events: 4 rows, 3 pre-ticked, merged card created, panel closed, correct toast — then the test cards were cleaned up. All 411 self-check cases pass.

本轮补上「保护我的修改」缺的另一半：**合并**。以前只能二选一（保留我的 / 采用新建议），现在可以**逐行挑**，把两版合成新的一版。

- **入口**：把两张卡并排比较（原有功能）后，比较面板上多一个「合并这两版」。
- **逐行挑选**：每行清楚标着 `共有` / `只有我的` / `只有新建议`；**默认勾上的都是我的行**，新建议里多出来的行默认**不**勾——不动手直接确认也是安全结果。
- **两个快捷档**：`只留我的`（恢复默认）、`全选`（两版都要）。
- **落成新版本，什么都不毁**：确认后新建一版候选（v1、v2…版本号自动递增），卡片上记下两个来源与「手工合并的第 N 版」说明；原件和两版原文**一个字都不动**，合并出来的这一版还能继续采纳、比较、再合并。
- **默认口径**：比较里已「当前采用」的那一版自动当「我的现用版」，另一版当「新建议」；都没采纳时以左栏为准。
- **真实浏览器验证**：headless Chrome 真实鼠标点击走完一条完整链路——打开比较 → 点「合并这两版」→ 面板出现 4 行、默认勾 3 行、新建议独有 1 行未勾 → 点「只留我的」仍为 3 行 → 点确认 → 画布上多出一张候选卡、面板收起、提示「已合并成新的候选版本（3 行），原件与两版原文都保留」→ 测试卡全部清理。
- **自检**：全量 **411/411 通过**（新增 11 项：两张不同内容卡前置、计划逐行且默认保留我的、每行来源标注、合并生成新候选、记录两个来源、原件未被改、版本号递增、空勾选被拒、同一张卡不能自合并、前端有合并面板与入口、自检不留痕迹）。
- **边界**：合并只做「按行拼接」，不做同句内字级改写；上限 200 行 / 2500 字，超出会提示精简；AI 重跑前的「影响范围提示」仍待下一轮补。

## 上一阶段：M5 · 真实浏览器走查与移动端适配（v0.71.0，2026-12-22）

> **English brief (v0.71.0)** — The workspace was finally walked through in a real browser: headless Chrome driven over the DevTools protocol, with genuine mouse events instead of script clicks, and layout measured at 1440, 768, 390 and 360 px. Every click landed on the intended button (advanced mode, history drawer, undo, language switch), and all eight pages render real content without sticking on *loading*. No horizontal overflow at any width, and every canvas button keeps a 40px tap target. On a 390px phone the canvas now starts 240px earlier (y 727 → 487) because the top navigation collapses into one swipeable row, the header becomes a single line and secondary hints fold away; the fixed AI bar shrank from 138px to 105px. Circling a region on an image no longer drags the page (`touch-action: none`). Desktop layout is unchanged. All 400 self-check cases pass. Limits stated honestly: touch gestures were checked under Chrome device emulation, not on a physical phone, and landscape phones were not tuned separately.

本轮（v0.71.0）把前几轮一直欠着的**真实浏览器走查**补上，并让画布在手机上也**基本能看、能点**。

- **真实点击走查**：用 Chrome headless + DevTools 协议发**真实鼠标事件**（不是脚本里直接 `click()`），逐个验证「进阶模式」「操作历史」「撤销」「中英切换」都点得中、点了有反应：进阶模式文案变「开」、历史抽屉能开能关、撤销给出「没有可撤销的操作了」、切英文后版本行变 `M5 · Mobile ready · v0.71.0` 且按钮变 *History*。
- **八个页面都不空**：流程与成果、专业团队、知识库、模型设置、技能清单、插件、环境自检、项目画布逐一打开，都有实际内容，不会卡在「正在加载」。
- **四档尺寸实量**：1440 / 768 / 390 / 360 逐档量到**横向溢出为 0**；桌面仍是 268px 侧栏 + 画布，行为不变。
- **手机首屏让给画布**：窄屏顶部导航收成一行横滑，顶栏并成一行并收起副标题，项目标签让位给下拉框——390px 手机上画布顶部从 y=727 提前到 y=487，首屏能直接看到画布。
- **触摸能圈选**：画布、圈选框、圈选图统一 `touch-action: none`，在图上拖圈不会把页面一起滚走。
- **按钮够大**：窄屏下工具栏、卡片、圈选气泡、画布工具抽屉的按钮统一 ≥40px 高，字号 12.5px；360px 窄机也不再多挤出一行。
- **输入条少挡**：底部固定 AI 输入条在手机上从 138px 收到 105px。
- **验证**：全量自检 **400/400 通过**（新增 8 项：移动端样式表可访问、平板/手机两个断点、触摸圈选不滚页面、窄屏侧栏横滑、按钮高度、输入条收紧、首页已引入移动端样式）。
- **边界**：本轮只做「基本可看、可点」；触摸手势是 Chrome 设备模拟下验证的，未上真机；横屏手机未单独调；画布内部拖拽/缩放手势与页面滚动的冲突未做专项优化。

## 上一阶段：M5 · 性能与易用性优化（v0.70.0，2026-12-22）

> **English brief** — With more cards on the canvas, images now load only when they scroll into view (`loading="lazy" decoding="async"`), and each card isolates its own layout and style work so dragging stays smooth instead of re-flowing the whole board. Past 80 cards a small note explains what was switched on, so a busy canvas never looks frozen. First-time users get a three-step guide on the empty canvas — comment, circle a part, receipt before execution — plus the shortcut line. Keyboard: `Ctrl/⌘ + Z` undo, `Ctrl/⌘ + Shift + Z` or `Ctrl + Y` redo, `Esc` to leave circling/arrow mode and close panels; shortcuts never steal keys while you type. All 392 self-check cases pass; browser automation stayed unavailable, so the front-end was verified through static assets and API replay rather than real clicks.

本轮（v0.70.0）解决两件实际使用中的事：**卡片多了不卡**、**第一次来知道从哪下手**。

- **图片分级加载**：图片卡改为滚动到位再加载（`loading="lazy"`）并异步解码，画布打开时不再一次性拉全所有大图。
- **卡片隔离重绘**：每张卡片用 `contain: layout style` 把自己的布局与样式计算框住，拖动、确认、删除只影响这张卡，不再牵动整块画布；没有用 paint 隔离，避免裁掉阴影和徽标。
- **卡片多时有说明**：超过 80 张时给出提示“图片滚动到位再加载，拖动更顺”，避免用户误以为卡死。
- **空画布三步引导**：提意见 → 圈局部 → 先回执再执行，每步一句话，并附快捷键说明。
- **键盘快捷键**：`Ctrl/⌘ + Z` 撤销、`Ctrl/⌘ + Shift + Z` 或 `Ctrl + Y` 重做、`Esc` 退出圈选/箭头模式并收起面板；在输入框里打字时不会抢键。
- **验证**：全量自检 **392/392 通过**（新增 7 项：`board_ux.js`/`board_ux.css` 已带优化、图片懒加载属性、卡片多时提示、首页引入新样式、引导与快捷键说明齐全等）；浏览器自动化本次仍不可用，前端仍以静态资源与接口复验为准，真实点击走查继续待补。

## 上一阶段：M5 · 画布撤销 / 重做与操作历史（v0.69.0，2026-12-22）

> **English brief** — Every canvas change is now a step you can take back. Before any board write succeeds the studio keeps a snapshot of the cards and the arrows; *Undo* restores the previous state in full and *Redo* puts it back. Steps are labelled in plain words ("ask AI", "confirm", "zoom", "redraw", "add/remove card") and the last 12 are listed in a small history drawer. A new change after an undo clears the redo branch, so you cannot accidentally re-apply something stale. History lives beside the project (`studio/board_history.json`), is capped at 30 steps, and never touches image files — undoing a zoom or redraw only removes the card, never rewrites the original. All 385 self-check cases pass; browser automation stayed unavailable, so the UI was verified through static assets and API replay.

本轮（v0.69.0）给画布加了**后悔药**：任何一步改动都能退回去，也能再做回来。

- **每步都留底**：服务端在任何画布写操作成功时，自动保存改动前的「卡片 + 箭头」快照，最多保留 30 步。
- **撤销 / 重做**：画布工具栏新增「撤销」「重做」，撤销整份还原到上一步之前，重做把刚撤销的那一步再做一次；撤销后再做新改动，旧的「重做」自动失效，不会误把过期状态套回来。
- **人话历史**：新增「操作历史」抽屉，列出最近 12 步（请 AI 回应、确认采用、局部放大、局部重绘、增删修改卡片……），带时间，便于回看刚才动了什么。
- **不碰图片文件**：撤销只还原卡片与箭头清单，原图、成果图、临时裁图一律不动；撤销一次「删除卡片」会把卡片原样找回来。
- **边界**：长期约束、工作台步骤、任务记录不在回滚范围内；历史按项目管理，不会跨项目串味。
- **验证**：全量自检 **385/385 通过**（新增 8 项：改动自动记步、标签与时间、撤销后卡片消失、撤销后可重做、重做后卡片回来、新改动使旧重做失效、删除卡片可撤销回来等）；浏览器自动化本次仍不可用，改为静态资源与接口复验。

## 上一阶段：M5 · 圈选区域直接局部重绘（v0.68.0，2026-12-22）

> **English brief** — A picked region can now be redrawn, not only cropped. Circle a part of an image card, describe how it should change, and press *Redraw this part*: the studio asks the image model for that patch only, pastes it back into a copy of the original at the exact pixel rectangle, and hangs the result as a pending card below the original. The original file and every confirmed output stay untouched, and the new card keeps the same ask/annotate entries, so a redraw can itself be circled and redrawn again. Without an image model the step still produces an honest marker image — the original with the rectangle outlined — labelled as such, so the flow never silently fakes a result. Empty region, empty description, missing card, non-bitmap source and oversized files are rejected before any generation. All 377 self-check cases pass; browser automation stayed unavailable, so the UI was verified through static assets and API replay.

本轮（v0.68.0）把圈选的区域真正「重出」：**圈住哪一块，就只改那一块**。

- **只重绘这一块**：圈选气泡里新增「重绘这一块」，用气泡里写的意见当“要怎么改”；已保存的圈注卡上也有同一按钮，改用卡片正文。
- **真拼回原图**：后端请生图模型只画这一块（提示词写明区域方位、只改这一块、周边衔接自然），按圈选矩形的像素尺寸对齐后贴回原图**副本**，落成 PNG 挂成「局部重绘（待确认）」卡片放在原图下方。
- **原图与成果不动**：原图文件、已确认成果一律不改；重绘卡默认待确认，卡上记着重绘要求、来源与所用模型。
- **没模型不假装**：未配置生成图片模型时，输出「重绘标注（待确认）」——原图上把要重绘的范围框出来，卡片说明写明“暂未配置模型”，不伪造重绘效果。
- **可继续迭代**：重绘卡本身是图片卡，能继续圈选、再重绘，形成逐级细化的闭环。
- **不合规直接挡**：没圈区域、没写要怎么改、源卡已删、源图不是位图（如放大用的裁切示意 SVG）、原图超过 12MB，都在生成前拒绝。
- **删得干净**：删掉重绘卡只清理它自己生成的临时图片。
- **验证**：全量自检 **377/377 通过**（新增 10 项：区域重出并挂卡、默认待确认不覆盖原图、来源与要求入卡、结果是可打开的 PNG、原图完好、未圈区域拒绝、未写要求拒绝、源卡不存在拒绝、删卡清临时图等）；浏览器自动化本次仍不可用，改为静态资源与接口复验。

## 上一阶段：M5 · AI 先回执再执行（v0.67.0，2026-12-22）

> **English brief** — AI no longer executes the moment you comment. Press *Get an AI receipt first* on an opinion card and the teammate writes a four-line receipt — what it understood, what it will change, what that affects, and what stays untouched — and stops there. Nothing is executed until you press *Confirm and execute*, and you can rewrite any line before confirming. The gate is enforced on the server, so asking AI to execute with a pending receipt is rejected; after execution the receipt is marked *Executed*. Without a text model the receipt is still produced from the card itself, so the flow never dead-ends. Receipts live on the opinion card, never touch outputs, and remain visible for review. All 367 self-check cases pass; browser automation stayed unavailable, so the UI was verified through static-asset checks and API replay.

本轮（v0.67.0）补上计划里的硬要求：**AI 先说清楚要干什么，用户点头后才动手**。

- **先回执**：意见卡主按钮变成「先请 AI 回执」，AI 只回四行——我理解您的要求 / 我准备改什么 / 会影响什么 / 不会动什么，然后停下，不生成任何建议、不改任何成果。
- **可改再确认**：回执四行都可直接改写，改完点「确认回执并执行」，AI 才真正执行并给出「AI 建议（待确认）」。
- **服务端把闸门**：回执未确认时直接请求执行会被拒绝并提示先确认，不靠界面禁用「假装拦住」。
- **执行后留痕**：执行完回执自动标为「已执行」，可随时回看当时说好要改什么；「⋯ → 重新回执」可再来一轮。
- **没模型也能用**：未配文本模型或模型没按格式回答时，用意见卡本身的信息生成可靠回执，流程不断。
- **范围边界**：本轮只做「先回执后执行」这一环，不含回执驱动的自动改图、撤销/重做与多轮回执差异对比。
- **验证**：全量自检 **367/367 通过**（新增 12 项：四行齐全且待确认、未确认不产生回应、未确认执行被拒绝、可改文字后确认、重复确认被拒、确认后才执行、执行后标已执行、可重新回执、非意见卡拒绝、卡片不存在拒绝等）；浏览器自动化本次仍不可用（客户端不支持子代理隔离），改为静态资源与接口复验；顺带把 `board.py` 中的资产清单抽到 `board_assets.py`，`board.py` 保持 768 行（≤800）。

## 上一阶段：M5 · 圈选区域触发局部处理（v0.66.0，2026-12-22）

> **English brief** — A picked region can now become its own picture. After you circle a part of any image card, press *Zoom into this part* and the studio crops exactly that rectangle into a standalone image and hangs it beside the original as a pending card. The crop is produced without any image library: the original is embedded as base64 inside a small self-contained SVG whose viewBox is the picked rectangle, so the pixels are real and the file opens anywhere. The original image is never modified, and the pending card keeps the same "ask AI / annotate a region" entries, which means you can circle a smaller part of the zoom and zoom again — looking closer step by step. Only PNG, JPG and SVG under 8MB are cropped automatically; anything else asks you to take a screenshot first. Deleting a zoom card removes only its temporary SVG. All 355 self-check cases pass; browser automation stayed unavailable, so the UI was verified through static-asset checks and API replay.

本轮（v0.66.0）把圈选的区域真正用起来：**圈住哪一块，就把那一块单独拿出来看**。

- **圈完就能放大**：圈选后弹出的意见气泡里新增「放大这一块」；已保存的圈注卡上也常驻这个按钮，随时可点。
- **真裁图，不是遮罩**：后端按区域把原图裁成一张独立图片（原图 base64 内嵌进自包含 SVG，viewBox 正好是圈住的那一块），浏览器直接显示，不依赖任何图像库或联网服务。
- **原图不动**：新卡片挂在原图右侧，标注「局部放大（待确认）」，原图文件与已确认成果一律不改。
- **越看越细**：放大卡本身也是图片卡，同样能「就这张图提意见」「圈选批注」，在放大图上再圈一块可继续放大，逐级深入。
- **不合规直接挡**：没圈区域、源卡已删除、卡片没有可裁的图、原图找不到、超过 8MB、格式不支持，都会在生成前给出明确提示，不留半成品。
- **删得干净**：删掉放大卡只清理它自己生成的临时裁图，原图与其他卡片都不受影响。
- **范围边界**：本轮做的是「裁出来单独看」，不含圈选区域直接重绘（生成新方案图）、自由套索与多区域合并。
- **验证**：全量自检 **355/355 通过**（新增 11 项：区域单独成图并挂卡、默认待确认且不改原图、裁切尺寸正确、放大图可直接打开、原图完好、放大图上可继续放大、未圈区域拒绝、源卡不存在拒绝、删卡清临时裁图、清卡后原图仍在等）；浏览器自动化本次仍不可用（客户端不支持子代理隔离），改为静态资源与接口复验；临时服务已清理。

## 上一阶段：M5 · 箭头指向某张卡片（v0.65.0，2026-12-22）

> **English brief** — Cards can now be linked with arrows that you draw yourself. Open a card's *more* menu, choose *Draw an arrow to…*, and the canvas enters arrow mode: every other card is outlined, one click on the target creates the arrow, Esc or 取消 leaves the mode. Arrows are stored per project as a simple from/to pair, so the same pair is never duplicated; clicking an arrow asks before removing it. Deleting either endpoint removes the arrow automatically, leaving no dangling lines. Arrows only express a relationship — they never change card text, and no project output file is touched. All 344 self-check cases pass; browser automation stayed unavailable, so the UI was verified through static-asset checks and API replay.

本轮（v0.65.0）：卡片之间可以拉箭头，明确"这条意见指向这张图"。

- **怎么连**：任意卡片「⋯ → 拉箭头指向…」，画布进入箭头模式，其余卡片高亮虚框；点一下目标卡就生成箭头，Esc 或「取消」退出。
- **看得见**：箭头画在卡片之间，带箭头尖，从起点卡右/左边缘连到目标卡对应边缘；缩放平移都跟着走。
- **重复不叠加**：同一对卡片只保留一条箭头，再连会提示"已存在"，不会铺满画布。
- **删得掉**：点箭头本身会先确认，再删掉这条线，不改任何卡片内容。
- **删卡自动清**：删掉箭头任意一端的卡片，箭头一并消失，不留悬空线。
- **只表达关系**：箭头不参与 AI 提示词、不改卡片正文、不动任何成果文件。
- **范围边界**：本轮不含箭头文字标签编辑、多段折线、按箭头批量建关联任务。
- **验证**：全量自检 **344/344 通过**（新增 10 项：箭头保存与回读、重复只留一条、不能指向自己、端点不存在拒绝、画布视图带箭头、删卡自动清理、删不存在的箭头拒绝、单独删除等）；浏览器自动化本次仍不可用（客户端不支持子代理隔离），改为静态资源与接口复验；临时服务已清理。

## 上一阶段：M5 · 圈选图纸局部批注（v0.64.0，2026-12-22）

> **English brief** — You can now annotate a specific part of a drawing instead of the whole image. On any image card press *Annotate a region*, drag a rectangle on the picture, and the opinion composer opens beside it with the picked area already attached. The region is stored on the opinion card as relative coordinates, so it keeps its meaning at any zoom, and the card shows a cropped preview plus a plain-language locator such as "upper-left area · 30% wide × 20% tall". Region opinions feed the AI only with that area: the reply prompt is restricted to it, a standing constraint keeps the locator in its text, and dispatching to a workbench step writes the locator into the requirement list. Out-of-range, too-small or orphan regions are rejected before any card is created. No project file is modified. All 334 self-check cases pass; browser automation was unavailable again, so the UI was verified through static-asset checks and API replay.

本轮（v0.64.0）接着 M5：意见不再只能说"这张图"，可以说"这张图的这一块"。

- **在图上圈**：图片卡（成果图、参考解读卡）新增「圈选批注」，点一下进入圈选态，在图上拖出矩形；松手后意见气泡开在图片右侧，已圈的区域直接带在气泡上。
- **区域看得见**：意见卡会显示这一块的裁剪预览，并写出人话位置，例如「左上区域 · 宽 30% × 高 20%」；放大缩小画布不会影响区域含义。
- **AI 只看这一块**：请 AI 回应时，提示词里明确写"只针对这块区域"，避免它泛泛点评整幅图。
- **约束与交办也带位置**：勾选「同时存为长期约束」时，约束正文带上区域方位；「交给工作台某一步」时，执行要求清单里同样带位置，后面复跑也能对上号。
- **不合规直接挡**：区域超出图片、圈得太小、没指定图片卡、来源卡已删除，都会在建卡前拒绝，不留半成品。
- **范围边界**：本轮只做矩形圈选，不含自由手绘套索、箭头指向、圈选区域直接触发局部重绘；成果文件一律不改。
- **验证**：全量自检 **334/334 通过**（新增 8 项：区域随卡保存、自动带原图标题与预览、越界拒绝、过小拒绝、缺图片卡拒绝、来源卡不存在拒绝、约束带上方位等）；浏览器自动化本次仍不可用（客户端不支持子代理隔离），改为静态资源与接口复验：`board_region.js` 等新文件均 200、首页已引用新样式；临时项目与本地服务均已清理。

## 上一阶段：M5 起步 · 画布就地提意见（v0.63.0，2026-12-22）

> **English brief** — M5 begins with the most essential part of human-AI collaboration: commenting exactly where you think of something. Double-click or right-click any blank spot on the canvas and a small composer opens right there, in canvas coordinates. Write an opinion, optionally pin it to a specific AI teammate, tick *Also save as a standing constraint* to write it into the confirmed-constraints list in the same save, and choose whether AI should respond immediately. The card lands where you clicked and keeps its place while you pan and zoom. Replies still arrive as *AI suggestion (pending)* and only take effect after you confirm; no output file is ever changed. All 326 self-check cases pass. Browser automation was unavailable in this session, so the UI was verified through static-asset checks and API replay instead of a live click-through.

本轮（v0.63.0）开始阶段 5，先做最核心的一条：**在哪里想到，就在哪里提意见**。

- **就地写、就地落**：画布空白处双击或右键，气泡直接开在鼠标位置；保存后意见卡落在同一坐标，平移缩放不会跑位。
- **顺手指定 AI 员工**：气泡里可选「自动匹配」或指定某位 AI 员工，不选则沿用原有自动匹配。
- **一次保存即成长约束**：勾选「同时存为长期约束」，这条意见会同时写进「主创已确认约束」，后续 AI 对话必须遵守；超过 600 字在建卡前直接提示，不留半成品。
- **回应可选**：勾选「保存后请 AI 回应」才会去请 AI；没配模型也能先把意见卡放下，之后随时再请回应。
- **规矩不变**：AI 回应仍是「AI 建议（待确认）」，需您确认后才生效，也不会自动改动任何正式成果文件。
- **工具条入口**：画布工具条新增「就地提意见」，在视野中央打开气泡，方便先看说明再用。
- **范围边界**：本轮不含圈选图纸局部、箭头指向、手绘批注与批量意见，留待 M5 后续小步。
- **验证**：全量自检 **326/326 通过**（新增 7 项：按点击坐标落卡、默认不带约束标记、勾选即写入约束清单、已是约束不重复添加、超长拒绝、拒绝后不留卡片等）；浏览器自动化本次仍不可用（客户端不支持子代理隔离），改为静态资源与接口复验：新模块与新样式均 200、首页已引用新样式与 v0.63.0、坐标 512/368 精确落位、删除后无残留；临时项目与本地服务均已清理。

## 上一阶段：M4 收口：多模态输入闭环完成（v0.62.0，2026-12-22）

> **English brief** — M4 is wrapped up within the canvas multimodal scope. Across v0.51–v0.61 the canvas gained: asset references, dragged assets, skill nodes, template layout generation, output nodes with editing/versioning/export, knowledge references inside AI replies, reference-reading cards, template drafts, and batch upload for both. Every AI result stays "AI suggestion" until the user confirms it, and no project file is overwritten. Two planned items are explicitly deferred, not claimed: native PPTX/HTML template parsing and PPTX/HTML re-layout export. Current re-layout outputs a reviewable PNG through the offline layout engine. All 319 self-check cases pass.

M4（阶段 4：多模态输入）按「画布内看图、拆模板、确认后使用」的范围收口，共 11 个小步（v0.51.0 → v0.61.0）。

**已完成**

| 计划任务 | 落地方式 | 版本 |
| --- | --- | --- |
| 草图/参考图上传 | 画布资产面板上传，图片归档到项目 uploads，节点可直接打开原图 | v0.59.0 |
| 视觉解读卡 | 客观描述 + 可借鉴/不照搬/应用建议/待确认问题，默认「AI 建议（待确认）」，可就地编辑 | v0.59.0 |
| 无视觉模型兜底 | 未配置看图模型时图片照存，生成空白解读卡手动填写，流程不断 | v0.59.0 |
| 解读确认后才生效 | 点「确认解读」才标为已确认并进入后续 AI 上下文 | v0.59.0 |
| 模板拆解 | 上传图纸/展板参考图拆出版式草案，挂成待确认节点，确认后进模板库 | v0.60.0 |
| 模板重排 | 模板节点用离线排版引擎生成 1600×1130 待确认排版图，重复生成不覆盖 | v0.54.0 |
| 批量处理 | 参考图一次最多 6 张、模板参考图最多 4 张，并排成节点，单张失败不拖累 | v0.61.0 |

**明确不做（不计入 M4，转 M5 前置遗留）**

- **L1 PPTX / HTML 原生模板拆解**：当前拆解基于图片参考图，尚未解析 PPTX 页面类型、字体层级与占位区。
- **L2 PPTX / HTML 重排导出**：当前重排产出 PNG 排版图，尚不能导出同风格 PPTX / HTML。
- **L3 应用映射开关**：解读卡确认后进入 AI 上下文与来源连线，但未做「逐项开/关 + 重跑前后对比」。

**验证**

- 全量自检 **319/319 通过，失败 0 项**。
- 浏览器实测覆盖 v0.59.0（解读卡确认/编辑）、v0.60.0（模板草案挂载与确认）；v0.61.0 批量上传因浏览器工具不可用，仅完成接口复验与前端语法检查，页面实测列入下次补测。
- 所有临时验收项目、草案、模板与临时服务均已清理。

## 上一阶段：多图批量解读（v0.61.0，2026-12-22）

> **English brief** — The canvas upload forms now accept several images at once: up to 6 sketches or references per batch for reading cards, and up to 4 drawings per batch for template drafts. The backend processes each image separately and lays the resulting nodes out in one row, so nothing overlaps. One bad file no longer aborts the batch — it is skipped and reported by filename, while successful images still become pending nodes. Without a vision model, image readings still fall back to blank cards for manual input; template drafts stay strict and report the missing model. Single-image behaviour is unchanged. This closes the remaining batch items of M4.

本轮（v0.61.0）把「多图批量解读」与「模板批量拆解」补齐，一次选多张图，逐张处理，结果自动并排上画布。

- **一次选多张**：参考图一次最多 6 张，模板参考图一次最多 4 张，超限直接拒绝并提示分批，避免一次压垮模型。
- **并排不叠**：批量生成的节点在同一行依次排开，不会互相遮挡，仍逐张待确认。
- **单张失败不拖累**：坏图或缺模型只影响那一张，成功的照常成节点，失败按文件名提示；全部失败才整体报错。
- **参考图的兜底照旧**：未配置看图模型时，图片仍然保存并生成空白解读卡，可手动填写。
- **模板拆解保持严格**：未配置看图模型时不生成草案、不建节点，只提示去配置，避免空白模板混进库。
- **单张行为不变**：仍可填名称、类型与补充说明，批量时名称字段不生效。
- **验证**：全量自检 **319/319 通过**，新增 6 项（多图并排成节点、单张失败保留成功项、超限拒绝、模板批量并排、模板部分失败等）。本轮浏览器自动化环境不可用（客户端不支持子代理隔离），未做页面实测；前端仅做语法检查，批量接口与节点坐标已在本地服务逐项复验。

## 上一阶段：模板草案挂上画布（v0.60.0，2026-12-22）

> **English brief** — Template drafts extracted from a drawing or board reference can now be placed on the canvas from the asset panel. Each draft becomes a pending node showing the main-drawing zone, palette, layout rules and reuse notes. Confirming the node writes the draft into the template library and marks the node confirmed; from there the existing template flow generates a layout for review. Discarding removes both the draft and its node but never touches confirmed templates. Same draft reuses the same node, and no project file is modified. This increment does not claim M4 completion.

本轮（v0.60.0）把「模板草案」也搬上画布：参考图拆出来的版式先上画布看，确认后才进模板库。

- **上传即拆解**：资产面板新增「模板草案」标签与上传入口，选一张图纸/展板参考图，后端复用既有拆解能力生成草案并直接挂成待确认节点。
- **草案看得懂**：节点直接显示主图区位置、四个配色色块、版式规则与复用建议，不用回工作台也能判断能不能用。
- **确认才进库**：节点上点「确认模板草案」才写入模板库，节点随即标为「已进入模板库」；之后在「模板」标签用原有流程生成待确认排版图。
- **放弃就清干净**：待确认草案可「放弃草案」，草案与画布节点一并移除；已确认模板不受影响，删除节点也不会误删模板。
- **一份草案一个节点**：重复挂载复用原节点并提示已在画布，不铺重复卡片。
- **范围边界**：画布内不做草案字段编辑（仍在模板页编辑），也不代表 M4 完成。
- **验证**：全量自检 **313/313 通过**，新增 8 项（上传成节点、清单标记、重复挂载复用、确认进库与移出草案、放弃清理、非法挂载拒绝等）；Chrome 实测「模板草案」标签、已在画布状态、节点卡片与确认按钮、英文界面，控制台无错误；确认与清理接口在本地服务复验通过。

## 上一阶段：参考图解读挂上画布（v0.59.0，2026-12-22）

> **English brief** — Reference sketches and images can now be uploaded straight from the canvas asset panel. The backend reads the image, drafts an editable reading card (objective description plus *borrow / avoid / how to apply / pending questions*) and places it on the canvas as a pending node. Nothing enters the AI context until you hit *Confirm reading*; editing happens in place and writes back to the same card, so the workbench and canvas never diverge. If no vision model is configured, the upload still saves the image and creates a blank card for manual input instead of failing. Deleting the node never deletes the reading itself. This increment does not claim M4 completion.

本轮（v0.59.0）把「参考图/草图解读」接进画布：看图和拍板在同一条线上，AI 先给建议，您确认后才算依据。

- **画布内直接上传**：资产面板新增「参考图」标签，内置上传入口，支持 JPG / PNG / WebP（10MB 以内），可选图片类型、名称与补充说明。
- **上传即成待确认节点**：后端解读图片后，把客观描述与可借鉴、不照搬、应用建议、待确认问题一起生成节点，标签为「参考解读」、状态为待确认，图片原图可直接打开。
- **确认才算依据**：节点上点「确认解读」才标为「已确认（用户）」，此后自动进入 AI 对话上下文；未确认前只是建议，不影响任何成果。
- **就地改、一处改**：画布上「编辑解读」可直接改描述与四类要点，保存写回同一张解读卡，工作台与画布看到的是同一份内容。
- **没有看图模型也不断线**：未配置视觉模型时，图片照样保存，并生成空白解读卡供手动填写，流程不中断。
- **删节点不删解读**：删除画布节点只是收起卡片，解读卡本身与既有讨论保留，可再次从资产面板挂回。
- **验证**：全量自检 **305/305 通过**，新增 11 项（上传成节点、清单标记、重复挂载复用、编辑写回、确认同步、确认后进入 AI 上下文、无模型兜底、非法挂载拒绝、删节点保留解读卡等）；Chrome 中英文实测上传挂载、确认、就地编辑、英文界面按钮与提示，控制台无错误。临时项目、脚本与服务均已清理。

## 上一阶段：成果导出与历史清单（v0.58.0，2026-12-22）

> **English brief** — Output nodes now carry *Export HTML* and *Version list* in the card menu. Export turns the current version (or a chosen history entry) into a self-contained HTML file downloaded straight from the browser, built by a small Markdown subset converter on the backend, so no project file is written. Version list reuses the existing override-history API and links each entry to its history file. Read-only outputs (web pages, PPTX, images) refuse export with a clear message. No model is called and this increment does not claim M4 completion.

本轮（v0.58.0）让成果节点不止能看，还能带走：导出一份文件，或翻出旧版本。

- **一键导出 HTML**：节点更多菜单里「导出 HTML」把当前版本转成自带样式的单文件网页并直接下载，浏览器下载、不在项目里另存文件；文字成果的标题、列表、引用、行内代码都能正确呈现。
- **历史清单就地展开**：「历史清单」调用既有覆盖历史接口，列出每一版的保存时间，点开即看对应历史文件；再点一次收起，不打断画布。
- **可用版本可导出**：导出支持指定历史版本，文件名自动带上版本号，便于对外发送或留档。
- **只读成果不导出**：网页、PPTX、图片等非文字成果没有可转换正文，会明确提示「这个成果不支持导出」，不会生成空文件。
- **范围边界**：不含 PDF 导出、批量导出或版本对比，也不代表 M4 完成。
- **验证**：全量自检 **294/294 通过**，新增 3 项（当前版本导出、历史版本导出、不支持成果拒绝导出）；Chrome 实测下载 `strategy_md.html` 且内容为用户当前版本、历史清单展开与收起、英文界面一致，控制台无错误。临时项目、脚本与服务均已清理。

## 上一阶段：成果编辑与历史入口（v0.57.0，2026-12-22）

> **English brief** — Editable text outputs on the canvas now carry an *Edit in workbench* entry. Clicking it opens the workbench and automatically loads that output into the existing override editor, where both editing and version history already live, so no second editor was built. After saving, the node reflects live state: it shows *Confirmed (user)*, opens the user version instead of the original, and shows *History available* once older versions exist. Output nodes remain read-only on the canvas and never rewrite project files. No model is called and this increment does not claim M4 completion.

本轮（v0.57.0）把「编辑」和「历史」接到成果节点上，入口统一指向工作台已有能力。

- **一键进入编辑**：文字类成果节点新增「去工作台编辑」，点击后切到工作台并自动弹出该成果的既有覆盖编辑器，正文就是当前版本，不用再自己找。
- **历史就在同一处**：编辑器里的版本回看、载入旧版、恢复 AI 原版全部沿用原逻辑；画布不复制第二套编辑界面。
- **状态实时回显**：保存后回到画布，节点自动显示「已确认（用户）」，打开地址改为用户版本；存在旧版本时提示「有历史版本」。
- **画布仍只读**：节点只做入口与状态展示，不改写任何项目文件；图片、网页、汇报文件等不可编辑成果只保留「打开成果」。
- **范围边界**：不含画布内直接编辑、版本对比或批量恢复，也不代表 M4 完成。
- **验证**：全量自检 **291/291 通过**，新增 3 项（可编辑标记、初始无历史、覆盖后用户版本与历史累计）；Chrome 实测进入编辑器、保存、用户版本回显、第二次保存出现历史与英文界面，控制台无错误。临时项目、脚本与服务均已清理。

## 上一阶段：成果节点挂上画布（v0.56.0，2026-12-22）

> **English brief** — Existing project outputs can now be placed on the canvas as read-only nodes. The asset panel lists HTML report, PPTX, canvas, comparison, minutes, strategy, brief analysis and charts that already exist in the project; adding one creates a single read-only node with a link to the original file. Repeating the add reuses the same node instead of duplicating it. Nodes never run anything, never join AI reference injection, and never modify project files. No model is called and this increment does not claim M4 completion.

本轮（v0.56.0）把「成果」也搬上画布：不再是图片和文字的零散入口，而是可定位、可打开的只读节点。

- **成果即成节点**：资产面板新增「成果」标签，列出项目里已存在的 HTML 成果页、汇报 PPTX、无限画布、方案比选、主创纪要、设计策略、任务书解读与比选图表；点击或拖入生成只读节点。
- **一份成果一个节点**：同一份成果重复添加会复用原节点并提示「这个成果已在画布上」，不会铺满重复卡片。
- **原始文件不改动**：节点只保存标题、类型与打开地址，点「打开成果」在新标签查看原始文件；画布既不改写文件，也不把成果当参考注入 AI 提示词。
- **范围边界**：不含成果编辑、版本回看、导出与迁移工具，也不代表 M4 完成；文字成果的编辑与历史仍在工作台。
- **验证**：全量自检 **288/288 通过**，新增 6 项成果节点检查；Chrome 实测成果标签、只读节点、打开链接、重复添加复用与英文界面，控制台无错误。临时验收项目、脚本与服务均已清理。

## 上一阶段：技能节点手动单步运行（v0.55.0，2026-12-22）

> **English brief** — Available skills can now be added to the canvas as executable nodes. Adding a node never runs it. Clicking *Run this skill* starts only the selected skill through the existing single-step task runner, with the original logs, step-run reconciliation and confirmation gates unchanged. The node shows its run count, latest task state and a link to confirm when required. Runtime state is derived from the existing task and flow data rather than duplicated on the card. No downstream step runs automatically; this increment adds no batch execution or new model calls and does not claim M4 completion.

本轮（v0.55.0）让技能从“参考卡”升级为真正可执行的画布节点，形成「添加技能节点 → 手动运行当前技能 → 原流程确认 → 查看状态」的最小闭环。

- **手动单步执行**：资产面板只把真实可用技能添加为「技能节点」，添加时不运行；用户点击「运行此技能」后，后端直接复用 `tasks.start_step()`，任务只包含当前选中的一个技能。
- **原链路不变**：技能仍由原技能引擎执行，继续沿用任务日志、`step-runs` 对账、画布要求与关键步骤确认门；等待确认时禁止重复启动，节点可直接跳到工作台确认。
- **状态同源可追溯**：节点保存运行次数、最近任务编号和最近运行时间；执行中、等待确认、已确认等动态状态从现有任务与流程节点计算，不维护第二套状态。
- **范围边界**：不会自动执行下游，不支持批量运行，不新增模型调用；重复运行遵循既有 `tasks.start_step()` 语义，本轮不新增防覆盖承诺，也不代表 M4 完成。
- **验证**：全量自检 **282/282 通过**，新增 10 项技能节点检查；Chrome 实测节点添加、中英文界面、单步运行、计数与等待状态、确认跳转及完成回显，确认后 `strategy` 仍未运行，控制台无错误。临时验收项目、脚本与服务均已清理。

## 上一阶段：模板节点生成待确认排版图（v0.54.0，2026-12-22）

> **English brief** — Preset and confirmed templates can now be added to the canvas as manually triggered nodes. Select one project image and click *Generate pending layout* to run the existing offline layout engine. Each run creates an independent 1600×1130 PNG, a real template-app record and a pending image card with source links and a run count. Confirmation stays synchronized between the canvas and the template workbench. Deleting a result removes only its own record and PNG; deleting the source template node never deletes its results. Source images and official outputs are never overwritten. No model is called, no fee is incurred, and no batch expansion or M4 completion is claimed.

本轮（v0.54.0）让模板从“可引用卡”升级为可手动运行的画布节点，形成「选模板 → 选一张项目图片 → 生成待确认排版图 → 确认或删除」的真实离线闭环。

- **手动单图生成**：系统预置与已确认模板都可添加为画布节点；选择一张项目图片后点击「生成待确认排版图」，直接复用现有 Pillow 排版引擎，不调用模型、不产生模型费用，也不会自动批量运行。
- **结果独立可追溯**：每次运行新增独立的 1600×1130 PNG、`template-apps` 记录和待确认图片卡，节点累计运行次数；结果通过 `ref_ids` 连线到模板节点及已有原图卡，重复运行不会覆盖旧结果。
- **确认与删除同源**：画布确认会更新同一条排版记录；在工作台确认或删除后，画布加载时也会对账。删除生成结果只删除该结果卡、对应记录和 PNG；删除模板来源节点不会级联删除结果，原图始终保留。
- **范围边界**：结果必须经过用户确认，不会自动替换正式成果；本轮不包含技能节点执行、自动排版、批量展开或 M4 完成声明。
- **验证**：全量自检 **272/272 通过**，新增 14 项模板节点检查；Chrome 实测两次独立生成、运行计数与来源连线、确认和删除同步，以及英文界面，控制台无错误。临时验收项目与服务均已清理。

## 上一阶段：知识参考进入 AI 回应（v0.53.0，2026-12-22）

> **English brief** — Knowledge, confirmed-template and skill reference cards can now be explicitly selected for a canvas question. The opinion stores a snapshot of each selected title and text at creation time and includes that snapshot in its AI request. Source links and reference counts make the relationship visible. Editing or deleting a source card never changes the existing snapshot or deletes the discussion. References are treated as user-provided material, not verified regulations, executed skills or applied templates. This increment does not modify official outputs or complete M4.

本轮（v0.53.0）把已经拖入画布的知识、已确认模板和技能参考卡接入当次 AI 回应，让「选中参考 → 提问 → 查看来源」形成可追溯闭环。

- **显式选择参考**：参考卡新增「选中并提问」，也可框选多张卡片；统一输入条提示本次会带入几条参考，每次最多 4 条，插件节点不参与参考注入。
- **当次快照**：创建意见卡时保存选中参考的 id、类型、标题和正文；标题最多 80 字、每条正文最多 2000 字。之后编辑原卡不会改变既有意见使用的快照。
- **回应可见来源**：意见和 AI 回复显示参考数量，画布绘制参考到意见的来源连线；删除来源参考卡不会删除意见或回复，删除意见仍沿用原有直接回复级联规则。
- **范围边界**：参考仅作为用户提供的当次素材进入提示词，不视为系统事实或可执行指令；不自动核实规范、不执行技能、不套用模板，也不修改正式成果，M4 尚未完成。
- **验证**：全量自检 **258/258 通过**；Chrome 实测双参考框选、两条来源连线、编辑来源后再次回应仍读取原快照、删除来源后讨论保留，以及英文按钮、计数和提示，控制台无错误。

## 上一阶段：资产拖入与插件节点（v0.52.0，2026-12-22）

> **English brief** — Knowledge, confirmed templates, skills and enabled healthy plugins can now be dragged directly from the asset panel onto the canvas. A plugin becomes a persistent, manually triggered node: dropping it never executes anything. Each click on *Run plugin* creates a separate reference-only result card linked to its source node, while the node records its run count. Earlier results remain unchanged, and the legacy plugin panel is still available. Knowledge, templates and skills remain reference cards; this increment does not claim skill execution or completion of M4.

本轮（v0.52.0）把「资产引用」升级为可拖入的画布入口，并让插件成为真正可手动运行的节点。

- **四类资产直接拖入**：知识库、已确认模板、技能和已启用且健康的插件都可点击添加，也可拖到画布空白处；落点会按当前缩放和平移换算，面板每次展开都会刷新资产状态。
- **插件节点手动运行**：插件拖入后只生成「待运行」节点，不会自动执行；用户点击「运行插件」才调用原有只读试运行接口，节点名称与说明以插件清单为准。
- **结果独立且可追溯**：每次运行生成独立结果卡，通过 `parent_id` 连线到来源节点；节点记录运行次数和最近运行时间，重复运行不会覆盖旧结果，原插件面板保持可用。
- **范围边界**：知识、模板、技能仍是参考卡，尚未实现技能执行、模板自动套用或引用自动注入 AI 提示词；本轮不代表 M4 已完成。
- **验证**：全量自检 **252/252 通过**；Chrome 实测插件拖入、两次独立运行、两条来源连线、运行计数与英文界面均通过，控制台无错误。英文复验时拆分运行次数与时间文本节点，确保 “Ran 2 times” 完整翻译。

## 上一阶段：画布资产引用（v0.51.0，2026-12-22）

> **English brief** — The canvas tools include an asset panel for knowledge, confirmed templates and skills. Each tab loads lightweight summaries, and one click creates a generic reference card on the current project board. Reference cards reuse the existing edit and delete actions. This first M4 increment establishes the asset-to-card path without executing skills or injecting references into AI prompts.

本轮（v0.51.0）打通「资产 → 画布参考卡」链路，让知识、已确认模板和技能可以先成为讨论中的可见参考。

- **资产面板**：画布工具抽屉新增「资产引用」，分知识库、模板、技能三个标签；只读取标题、分类和摘要等轻量字段，模板仅列已确认项。
- **通用引用卡**：点击「引用到画布」生成 `type="reference"` 卡片，记录来源类型、来源 id、标题与正文；直接复用画布现有编辑、保存和删除能力。
- **接口**：新增 `GET /api/board-assets` 与 `POST /api/projects/{pid}/board/reference`；卡片仍保存在项目 `studio/board.json`，不调用模型、不修改正式成果。
- **验证**：全量自检 **248/248 通过**；Chrome 实测三个标签、知识与技能引用、引用卡编辑删除和英文界面均通过，控制台无脚本错误。

## 上一阶段：版本谱系与跨节点分支（v0.50.0，2026-12-21）

> **English brief** — Candidates now form a real version lineage. Any card or any existing candidate version can spawn a new branch, so a chain can grow across nodes instead of only one level beside the original. Every version carries a stable number, its parent version and its child branches; adoption keeps a single pointer per lineage, and switching to another version demotes the old one to history without deleting it. A read-only lineage panel shows the original, every version, its status, time and source, and can pan to any version or continue from it. M3 is now complete.

本轮（v0.50.0）把“候选版本”升级成真正的版本谱系：从任意卡片或任意一版候选都能继续分支，采纳只有一枚指针，切换采用不删历史。

- **跨节点分支**：候选卡上新增「在此版本继续」，可从 v1 再分 v2、从 v2 再分 v3；同一原件也可另开并列分支。每版记录谱系根、版本号、父版本与来源（卡片 / 候选）。
- **采纳只有一枚指针**：同一条谱系同时只有一个「当前采用」。切换到 v3 时，原来采用的 v2 自动降为「历史版本（已被更新版本替换）」，文字、时间、分支全部保留；需要时可以再切回 v2。
- **谱系面板看全历史**：新增只读面板，列出原件与全部版本——版本号、状态、父版本、分支去向、字数、时间与交办情况；缩进体现分支层级，每版可「定位」到卡片，也可「在此版本继续」。
- **版本比较带元数据**：`/board/compare` 返回每张卡的版本号与是否当前采用，并给出 `same_lineage / adopted_version`；比较面板标出 vN、「当前采用」和「同一谱系，当前采用 v2」。
- **接口**：新增 `GET /api/projects/{pid}/board/cards/{cid}/lineage`，返回 `root / versions / adopted / adopted_version / count / branch_points`；`POST .../cards/{cid}/candidates` 现在允许以候选为源，生成 `version / lineage / source_kind`。
- **验证**：全量自检 **242/242 通过**（新增 `part_lineage` 13 项，覆盖跨节点派生、谱系结构与分支点、采用切换与回退、比较元数据、丢弃后禁止派生）；Chrome 实测谱系面板三版齐全、从 v2 继续分出 v4、采纳切换后 v3 变历史版本、比较面板显示 v2 与当前采用、英文界面无中文残留、面板无横向溢出。

## 上一阶段：审核节点与收件箱统一（v0.49.0，2026-12-21）

> **English brief** — The confirmation inbox now covers every review node, wherever it lives: workbench gates, canvas AI replies waiting for your confirmation, unresolved canvas opinions, and projects whose flow finished but whose results you have not signed off. Each row carries the real card or step id, so one click jumps straight to that node — the canvas pans to the exact card and flashes it, or the workbench scrolls to the final sign-off button. The inbox still only aggregates and navigates; it writes nothing and does not become a second review UI.

本轮（v0.49.0）把“审核节点”和“待我确认收件箱”对齐：不管待办长在工作台还是画布上，都能在收件箱里看到并一点直达。

- **五类待办一处看全**：工作台等待确认的步骤、画布上等您确认的 AI 回复、画布上还没标为已解决的意见、全流程跑完但还没终审的项目、三类 AI 草稿（知识/模板/技能）。原来漏掉的“AI 回复待确认”和“待终审”都补上了。
- **点一下就落到那张卡**：收件箱条目带上真实卡片 id（`data-card`）或步骤 id。点画布类条目会先切到该项目、再重绘画布，然后把目标卡挪到视野中间并闪一下；点终审条目回到工作台并滚到「确认项目成果」按钮。
- **接口只加字段**：`GET /api/inbox` 新增 `replies`（画布 AI 回复，含 `card`）与 `finals`（待终审项目），`opinions` 每条也带上首张卡的 `card`；`total` 把新增项一并计入，前端徽标数字自然对齐。
- **仍然只做聚合**：收件箱不写任何数据、不复制第二套确认界面；点了就跳到原节点处理，行为与直接在工作台/画布上操作完全一致。
- **中英完整**：两组新标题（`画布 AI 回复待确认（N 条）`、`全部完成待终审（N）`）、空态与条目副标题都有英文对照。
- **验证**：全量自检 **229/229 通过**，新增 `part_inbox` 6 项（意见带卡片 id、回复带卡片 id、工作台确认进收件箱、待终审进收件箱、总数覆盖新增项）；Chrome 实测五类分组齐全、点击回复条目切到画布并居中闪烁、点击意见条目同样定位、点击终审条目回到工作台且按钮可见、英文抽屉无中文漏译。

## 上一阶段：失败恢复，从断点接着跑（v0.48.0，2026-12-21）

> **English brief** — A failed or stopped task can now be resumed without repeating completed steps. The workbench shows the exact remaining scope before you confirm, then creates a new task through the existing queue; the old task and its log remain available as history. Resume is refused while a task is running or waiting for confirmation — at a confirmation gate, confirm or reject instead. Every gate, dispatched canvas requirement and output reconciliation behaves exactly as in a normal run, and the interface and confirmation dialog are bilingual.

本轮（v0.48.0）补上失败恢复：从断点步骤补跑剩余范围，已完成的步骤不重跑。

- **谁能续跑**：只有 `failed / cancelled` 任务显示「从断点接着跑」；等待确认时请直接确认或否决，任务正在运行时也不能另起续跑。
- **范围先说清**：任务面板显示“剩余 N 步”和完整步骤链；点击后确认框再列一次范围，并明示“已完成的步骤不会重跑，确认点照常停下”。
- **还是原来的执行器**：`tasks.resume_task()` 取原任务 `steps[step_index:]`，交给现成的 `start_task()`。逐步执行、确认门、画布要求与运行对账全部复用，不新增第二套执行逻辑。
- **历史不丢**：续跑会生成新任务号，旧失败/停止任务及日志保留；接口为 `POST /api/tasks/{tid}/resume`，不满足条件时返回可读原因。
- **中英完整**：按钮、剩余范围、停止提示、确认框和成功反馈均有中英文；英文确认框中的步骤名也会翻译。
- **验证**：全量自检 **223/223 通过**，新增 `part_resume` 4 项；Chrome 实测失败任务只补跑 `draw / film`、停止任务只补跑 `strategy / workshop`，两次接口均返回 200，续跑后确认门仍暂停，英文确认框无中文漏译，页面无脚本错误。

## 更早阶段：上游一变，下游标待更新（v0.47.0，2026-12-21）

> **English brief** — Staleness is now visible without anything being re-run. A step is marked *Needs update* when any upstream step (following built-in flow links **and** the dependencies you added) finished successfully **after** it did. The mark is derived on read from the existing run records, so no extra state file is written and no downstream generation is ever triggered automatically. Affected nodes get an amber badge, and the inspector explains which upstream changed and that old outputs are kept, never overwritten — catching up is one click on *Run downstream from here*.

本轮（v0.47.0）解决“上游改了，下游还不知道”：只标记，不擅自重跑，旧成果一律保留。

- **怎么判定**：某步的上游（含传递上游）最近一次成功完成时间晚于本步，就标“待更新”。数据全部来自已有的 `studio/step_runs.json`，**没有新增状态文件**，读的时候现算。
- **自己加的依赖同样算数**：给「演示视频 → 汇报文件」加一条依赖后，演示视频一旦更新，汇报文件立刻被标；没这条线时它再新也不影响别人。
- **不冤枉没跑过的步骤**：从没跑过的步骤是“还没做”，不会被标成“过期”。
- **界面上怎么看**：受影响的步骤节点描成琥珀色并挂「待更新」小徽标；检查器里写清“上游 解读任务书 在这之后又有新版本。旧成果保留、不会被覆盖；要跟上就点下方「从这一步往下跑」。”中英文都已配。
- **接口**：`GET /api/projects/{pid}/step-runs` 的返回多了 `stale` 字段（`{步骤号: {since, reasons}}`），前端 `S.stepStale` 与对账记录一起刷新。
- **验证**：自检 **219/219 通过**，新增 `part_stale` 5 项（无连线不影响、加连线后标待更新且理由正确、上游重跑后多个下游齐标、自身不标、没跑过不标）；Playwright 用 mock 对账接口实测徽标数量与位置、检查器提示、英文 “Needs update / Upstream … never overwritten”、390px 无溢出、控制台无报错。

## 更早阶段：下游范围执行（v0.46.0，2026-12-21）

> **English brief** — You can now run **a scope, not just a step**. Each step node has *Run downstream from here*: the scope is computed from the dependency graph (built-in flow links plus the ones you added), shown before anything runs, and confirmed in a dialog that lists the exact steps. Execution reuses the existing task queue, so confirmation gates still pause, opinions dispatched on the canvas are still carried into each step, and every step writes its own reconciliation record. While a task is running or waiting for confirmation, starting another scope is refused with a plain reason.

本轮（v0.46.0）把“重跑这一步”扩成“从这一步往下跑”：范围由依赖图说了算，不用整项目重来。

- **范围先给人看**：检查器按钮下方直接写“从这一步往下跑共 N 步，确认点照常停下”；点按钮后确认框列出完整链路，例如「演示视频 → 汇报文件 → 无限画布成果 → 交付完整性检查」，取消就什么都不执行。
- **你加的连线算数**：给「演示视频」加一条到「汇报文件」的依赖后，它的下游范围立刻从 1 步变 4 步；没加之前它只有自己（流程里它本来没有自带下游）。
- **执行还是原来那套**：`tasks.start_downstream()` 只负责把依赖图算出的范围交给 `start_task`，逐步执行、确认点暂停、画布意见交办、每步对账全部沿用，不另起一套执行器。
- **不会撞车**：已有任务在跑或等确认时，再起下游范围会被拒（“当前还有任务在跑或等您确认，请先确认或停止，再执行下游范围”）。
- **接口**：`POST /api/projects/{pid}/steps/{sid}/downstream`；范围算法在 `board_links.downstream()`（含本步，沿连线取可达节点，按流程顺序返回）。
- **验证**：自检 **214/214 通过**，新增 `part_downstream` 7 项（九步全覆盖、确认点停下、等确认时拒起、无下游只跑自己、加连线后范围变大、未知步骤被拒、项目可清理）；Playwright 实测范围提示 1 步 → 4 步、中文与英文确认框文案、取消后不产生任务、390px 无溢出、控制台无报错。

## 更早阶段：连线有类型（v0.45.0，2026-12-21）

> **English brief** — Connections on the canvas are now **typed**. Every step node declares what it accepts and what it produces (task brief, brief analysis, strategy, direction, scheme comparison, drawings, film, report, canvas). The inspector shows those ports and the step's upstream dependencies: the ten built-in flow links are marked *Built-in* and cannot be removed, while the ones you add can be disconnected at will. A new dependency is checked on the server first — wrong type, self-link, duplicate, or a link that would loop the flow back are all refused **with a plain-language reason**, and nothing is written when it fails. Extra dependencies show as a small `＋n` badge on the node.

本轮（v0.45.0）给连线装上类型：接得上才能连，接不上会告诉你为什么。

- **先说清楚端口**：检查器多了“接口（端口）”——这一步能接什么（如“设计方向、方案比选”）、产出什么（如“方案比选”）；九步的端口表与报错文案共用一份数据，不会两处各写一套。
- **依赖看得见**：检查器“上游依赖”列出这一步的上游。流程自带的 10 条标“流程自带”、不能删；你自己加的显示成果类型，旁边就是“断开”。
- **四种情况直接挡下，并说明原因**：类型对不上（“接不上：「解读任务书」产出的是「任务解读」，「方案体量、指标与比选」需要的是「设计方向、方案比选」”）、自己连自己、两处已有连线、会形成循环（“连不了：接上之后会形成循环依赖……请先断开旧的连线”）。
- **不会偷偷写文件**：校验不通过时接口返回 400 原话，`studio/links.json` 一个字节都不写；只有通过才落库。
- **节点上有徽标**：额外依赖数显示为节点左上角 `＋n`，一眼看出哪一步除了流程还多接了东西。
- **接口**：`POST /api/projects/{pid}/links`（`{from, to}`）、`DELETE /api/projects/{pid}/links/{id}`；画布数据 `/board` 一并返回 `links`（节点端口 + 全部连线）。
- **验证**：离线逐条实测五种情况（类型不符 / 自连 / 重复 / 成环 / 自带不可删）提示与预期一致；界面实测检查器渲染“接口（端口）”与“上游依赖”两段、端口文案为“设计方向、方案比选”。自检新增分区 `part_links`（9 项）——全量自检本轮被本机套接字资源占满挡住，详见 debug_log 第 79 节。

## 更早阶段：变化卡（v0.44.0，2026-12-21）

> **English brief** — Reconciliation can now be **kept on the canvas**. The step inspector has a *Put these changes on the canvas* button: it writes one record card (chip: run reconciliation / system record) listing how many canvas requirements the run carried, when it ran, the requirement texts, and every file added or updated. The card is an ordinary canvas card — draggable, editable, deletable — and the view jumps to it. Nothing is auto-generated: it only happens when you click, so the projection layer stays read-only by default and the canvas is never flooded. A step that has never run is refused with a plain message.

本轮（v0.44.0）把对账结果变成画布上可讨论的一张卡。

- **点一下才生成**：检查器“运行对账”段末尾多了“把本次变化放到画布”，生成一张标签为“运行对账（系统记录）”的卡片，内容是本次要求几条、运行时间、要求原文（最多 5 条）与产出变化清单（最多 8 个文件，标新增 / 更新）。
- **是普通卡片**：可拖动、可编辑、可删除，和意见卡一样参与后续讨论；生成后画布自动定位并闪一下。
- **不自动、不刷屏**：只有你点才生成；跑过才允许生成，没跑过的步骤直接提示“这一步还没跑过”。
- **接口**：`POST /api/projects/{pid}/steps/{sid}/to-canvas`；卡片落在 `studio/board.json`，不覆盖任何成果文件。
- **验证**：自检新增 2 项（可放变化卡、没跑过的步骤不能放），共 **198/198 通过**；Playwright 实测按钮中英文案（`Put these changes on the canvas`）、点击命中接口、卡片渲染出“运行对账（系统记录）”、390px 无横向溢出、控制台无报错。

## 上一阶段：对账回到画布（v0.43.0，2026-12-21）

> **English brief** — The canvas and the workbench now read from **the same reconciliation record**. Each step node on the canvas flow strip carries a small badge (`requirements/output-changes`, e.g. `2/2`), and clicking the node opens the inspector with a **Run reconciliation** section: how many canvas requirements that run carried (with up to three of them listed), what changed in the outputs (up to five files, each marked added or updated), and when it last ran. A **Re-run this step** button sits right in the inspector, so you can act from the canvas without switching pages; the backend still refuses to re-run while a task is running or a step is waiting for confirmation. The canvas page now loads the reconciliation data together with the board, so the badges stay in sync after a re-run. Nothing on the canvas is writable by this layer — it projects facts only.

本轮（v0.43.0）让画布和工作台看到同一份事实，并且在画布上就能动手。

- **节点上有徽标**：流程节点带里每个跑过的步骤右上角显示 `要求数/变化数`（如 `2/2`），没跑过的不显示，避免满屏数字。
- **检查器里说清楚**：点节点右侧弹出“运行对账”——本次要求共几条（最多列 3 条原文）、产出变化几个文件（最多列 5 个，标“新增 / 更新”）、最近一次运行时间；没跑过则提示“这一步还没跑过”。
- **画布上直接重跑**：检查器底部新增“重跑这一步”，不用跳回工作台；后端仍会拒绝“任务在跑 / 该步正等确认”的情况，避免越过闸门。
- **数据同源**：画布加载时一并拉取 `/api/projects/{pid}/step-runs`，重跑后刷新即同步；工作台与画布显示的都是同一份记录，不再各猜各的。
- **只读仍只读**：这一层依旧只投影事实，不在画布上写任何项目文件。
- **验证**：Playwright 实测徽标 `2/2`、检查器中英两版文案完整（`Run reconciliation` / `Requirements this run` / `Output changes: 2 files`）、重跑按钮命中 `/steps/design/rerun` 并给出提示、390px 无横向溢出、深色主题正常；自检仍为 **196/196**（本轮只动前端投影层，后端接口复用）。

## 上一阶段：单步重跑（v0.42.0，2026-12-21）

> **English brief** — Change one thing, re-run one step. Every step card now has a **Re-run this step** button: it re-executes just that step (not the whole flow), carries whatever canvas requirements are attached to it, ends in “AI suggestion (pending your confirmation)”, and refreshes the reconciliation line. The button stays hidden while a task is running or while that step is waiting for your confirmation, so it can never be used to skip a gate. Re-running resets the project's final confirmation flag — results changed, so you confirm again. Also fixed: the self-test client now uses plain short HTTP requests, because this machine's `http.client`/`urllib` threw `WinError 10048` (local port conflict) after roughly 50 connections, which made self-tests fail at random points. No model is called, no output file is rewritten, and the V1 command line is untouched.

本轮（v0.42.0）把上一轮的“对账”变成“可动手”：发现产出没变，就在这一张卡上带上意见重跑，不用整条流程重来。

- **一步一按钮**：工作台 9 个步骤卡里，除了“交付检查”，每张卡都多了“重跑这一步”。点了只跑这一步，日志写“单步重跑：…”，接口为 `POST /api/projects/{pid}/steps/{sid}/rerun`。
- **不会绕过闸门**：任务正在跑、或这一步正等着您确认时，按钮不显示；正在确认的那一步要先“确认 / 否决”，避免一个按钮把关键确认点跳过去。
- **跑完回到待确认**：重跑完成同样停在“AI 建议（待确认）”，并把该步的确认状态清掉；项目整体也会回到“待确认”，因为成果变了需要您再拍一次板。
- **重新对账**：重跑会重写该步的对账记录（要求几条、产出新增 / 更新几个文件），步骤卡那一行随之刷新。
- **画布意见照旧带上**：重跑前已确认过一次的步骤，它的画布意见在确认时被清成“已解决”，所以重跑带的是 0 条；想带新要求，先在画布上写并交给这一步，再点重跑。
- **自检修复（重要）**：本机 `http.client` / `urllib` 在连续约 50 次短连接后会报 `WinError 10048`（本地端口冲突），导致自检在随机位置中断。自检请求改为裸 socket 发 HTTP/1.0 短请求后恢复正常，连续两次跑满 **196/196 通过**。
- **验证**：Playwright 实测按钮 8 个（9 步去掉交付检查）、中英文案（`重跑这一步` / `Re-run this step`）、点击命中正确接口并给出提示、390px 无横向溢出、控制台无报错。

## 更早阶段：执行对账（v0.41.0，2026-12-21）

> **English brief** — Every workbench step now **keeps a receipt of each run**. Before a step starts, the app snapshots the canvas requirements attached to it (the “opinions” you sent over) and writes them to a readable file, so the requirement list is *carried into* the run instead of living only in the UI. After the step ends, it compares the step's registered outputs against that snapshot and reports **what actually changed** — files added, files updated, or “no output change”. Each step card shows one line: *Requirements this run: 2; outputs: 1 added · 1 updated* (hover for the file names), and the task log prints the same reconciliation. Because the snapshot is stored separately, the receipt survives the point where confirming a step clears its canvas notes. No model is called, no output file is judged or rewritten, and the V1 command line is untouched. Works in Chinese/English, three themes and 390px.

本轮（v0.41.0）把“要求交下去”补成一条能对账的闭环：运行前带上要求，运行后说清产出变没变。

- **运行前带上要求**：每步开跑前，把挂在它上面的画布要求拍成快照，并落成一份可读清单 `studio/step_requirements/<步骤>.md`（含时间、任务号、条数与逐条文字），任务日志同时打一行“已带上画布交办的要求 N 条”。
- **运行后核对产出**：跑完（成功 / 失败 / 取消都会核对）按该步骤登记的输出路径做对比，算出**新增几个文件、更新几个文件**，日志写“对账：本次要求 N 条；产出新增 a 个、更新 b 个”。
- **步骤卡一行看懂**：工作台每个步骤卡下面多一行 `本次要求 N 条；产出变化：新增 a · 更新 b`（鼠标悬停显示具体文件名）；产出没变时明确写“产出未见变化”，提示可补充意见后重跑，而不是让人以为跑成功了。
- **确认后仍可对账**：快照与产出结论单独存在 `studio/step_runs.json`，确认该步会清掉画布要求（原有闭环），但这次运行的“要求几条、产出变了什么”仍然留着可查。
- **不评好坏、不动成果**：只统计文件大小与修改时间的变化，不判断内容质量，不覆盖任何图纸 / PPTX / HTML，也不改 V1 命令行参数。
- **后端**：新增 `studio/step_run.py`（`begin` 记要求与基线、`finish` 算差异、`summaries` 给界面）；`tasks.py` 在每步前后各调一次；接口 `GET /api/projects/{pid}/step-runs`。自检新增 4 项，共 188 项全部通过。
- **适配**：中英词条补齐（`本次要求 N 条` 等 5 条句式），深色 / 高对比 / 390px 实测通过，控制台无报错。

## 上一阶段：候选落地到工作台（v0.40.0，2026-12-21）

> **English brief** — An adopted candidate can now be **sent to a workbench step**. Pick a step in the candidate card and press *Send this version to the step*: the board writes that version into the step's **requirement list** (the notes the workbench shows before running it), marks the candidate as “sent”, and keeps everything reversible — *Withdraw* removes the requirement and the mark. Nothing generated is overwritten: no drawing, no PPTX, no HTML is touched, and no model is called. Steps already confirmed are refused with a plain-language reason, so the confirmation gate stays intact. Works in Chinese/English, three themes and 390px.

本轮（v0.40.0）把上一轮的“采纳”接到工作台，让候选真的能落地：

- **采纳才可交办**：候选卡采纳后多出“步骤下拉 + `用这一版交给该步`”，没采纳的候选点不了（后端也会拒绝）。
- **写的是执行要求**：交办后这一版的文字进入该步骤的**执行要求清单**（工作台里看到的待办要求），卡片打上`已交办：步骤名`，方便对账。
- **不覆盖任何成果**：图纸、PPTX、HTML 一个字节都不动，也不调用模型；这是“把要求交下去”，不是“重写成果”。
- **可撤回**：点`撤回`同时清掉该步要求和卡片标记，随时回到未交办状态。
- **门禁不被绕过**：已确认生效的步骤拒绝交办，提示“如需修改请先在工作台重新执行该步骤”。
- **复用同一条链路**：与意见卡“交给这个步骤”共用 `step_notes` 与撤回逻辑，工作台确认该步时仍会自动把这些要求标为已解决（闭环）。
- **后端**：`board_candidate.apply_to_step()` + `POST .../board/candidates/{id}/apply`；`undispatch` 同时清理候选的交办标记。自检新增 4 项，共 184 项全部通过。
- **适配**：中英词条补齐，三主题、390px 窄屏实测通过，控制台无报错。

## 上一阶段：候选版本与并排比较（v0.39.0，2026-12-21）

> **English brief** — A selected card can now grow a **candidate version** instead of overwriting anything. Press *Change this* with an empty input and the board copies the card into an editable **candidate** placed beside the original (360px to the right, so several versions sit side by side instead of stacking). Edit it in place, press *Compare with original* to open a read-only **side-by-side panel**: discipline, status, word count, linked drawing for each version, plus a line-level diff (*same lines / only on the left / only on the right* with one sample line each). *Adopt this version* only **labels** the candidate as adopted and marks the original as “new version exists (label only)” — the original text is never rewritten, no official output is touched; *Drop* merely marks a candidate discarded and it can still be deleted. Candidates never ask the model, so nothing is billed. Works in Chinese/English, three themes, and at 390px without horizontal overflow.

本轮（v0.39.0）让“改这张”落成可以并排挑选的候选，而不是覆盖原件：

- **选中即出候选**：选中一张卡点`改这张`（输入框留空），画布在原件右侧并排复制出一版**候选卡**（虚线浅黄、标“候选版本（待采纳）”），并且直接进入编辑态，改完点`保存修改`。
- **多版并排不重叠**：第二、第三版候选依次再往右排（每版 360px），不会互相盖住，最多三版可以一起比较。
- **并排比较（只读）**：候选卡上点`和原件比较`，右下浮出比较面板——每版一列，列出专业、状态、字数、关联图纸，下方给出**行级差异**：`相同行 / 只在左 / 只在右`，并各给一条样例；面板只读，不改任何文字和文件。
- **采纳只打标**：点`采纳这一版`确认后，候选标为“已采纳（原件未改动）”，原件头上一行加“已出新版本（仅标注）”，**原件文字一个字都不改**，正式成果文件也不动。
- **丢弃可复原**：`丢弃`只是把这个候选标成“已丢弃的候选”，随时可以再`删除`，不影响原件。
- **后端**：新增 `studio/board_candidate.py`（生成候选 / 采纳 / 丢弃 / 本地比较），接口 `POST .../board/cards/{id}/candidates`、`POST .../board/candidates/{id}/adopt`、`POST .../board/candidates/{id}/drop`、`POST .../board/compare`；比较全程不调模型。自检新增 9 项，共 180 项全部通过。
- **适配**：中英文词条补齐，三主题（浅色 / 深色 / 高对比）与 390px 窄屏实测通过，控制台无报错。

## 上一阶段：选中感知的统一命令条（v0.38.0，2026-12-21）

> **English brief** — Selecting anything on the canvas now feeds the bottom command bar. Click a card or a step node and a strip appears showing **what** is selected with one-tap intents: *Ask about this / Change this / Compare these* (two or more) / *Clear selection*. The router receives the selection, binds the target, inherits the card's discipline when no keyword matches, and treats a short imperative on a selected output as an **adjustment**. Before acting it returns an **intent preview** — discipline, intent, target, and what will be touched: *new candidate only, official outputs untouched*, *uses image generation*, *needs your confirmation*, *answer only*, *references the drawing but never overwrites it*. When a high-cost action is uncertain the bar **asks instead of acting**, offering at most two intent candidates plus “use the detected intent”. Selecting an image card auto-associates it as the drawing to change, so the project, discipline and reference are never re-picked. Works in Chinese/English, three themes and at 390px width.

本轮（v0.38.0）把“选中”变成输入的一部分，选中成果到出候选不再离开画布：

- **选中即上下文**：点卡片（或流程步骤节点）底部浮出“已选中：类型 + 名称”，后面跟一键意图——`问这张` / `改这张` /（框选两张以上）`和它比较` / `取消选择`；草稿里已有文字时点按钮直接带着意图发出。
- **意图预览**：发送前就能看到“专业 · 意图 · 目标 · 影响范围”，风险用短标签说清：`出新的候选，不覆盖正式成果` / `会产生生图费用` / `需要您确认` / `只回答，不改任何文件` / `引用选中对象，不改原图`。
- **不再重复选**：选中图片卡会自动把它设为“关联图纸”（画布工具条显示“已关联”），文本没命中专业关键词时专业从卡片继承，项目无需再选。
- **低置信不擅自动手**：生图、确认这类高成本动作拿不准时，或“选中图片后一句含糊短语”时，命令条先给最多两个意图候选加一个“按识别结果继续”，点了才执行；实测该路径不会新增任何卡片。
- **选中对象优先**：选中成果后说“再简洁一些”，按“调整”处理——在画布上出新的候选卡，不改原图。
- **后端**：`route(text, pending, selection, action)` 新增 `intent / target / scope / risks / clarify` 字段，`/api/route` 透传 `selection` 与 `action`；自检新增 9 项，共 171 项全部通过。
- **适配**：三主题、中英文词条、390px 窄屏实测通过，控制台无报错。

## 上一阶段：画布缩略图导航（v0.37.0，2026-12-21）

> **English brief** — A **mini map** now sits in the bottom-left corner of the canvas: it draws every card as a small colour-coded block (images blue, opinions amber, AI replies green, plugin results purple, groups dashed) plus an amber frame for the **current viewport**. Click anywhere on the map to jump there, or drag inside it to pan continuously; the viewport frame follows real panning and zooming without redrawing the map. The panel lifts itself above the fixed bottom input bar so it never gets covered, collapses to “Hide”, works in Chinese/English and in light / dark / high-contrast themes, and stays inside the canvas at 390px width. It is display-only — card coordinates and project files are untouched.

本轮（v0.37.0）给无限画布补上“全局视角”，远距离卡片一键跳转：

- **缩略总览**：画布左下角一张小地图，把所有卡片按类型画成小色块（图片蓝、意见琥珀、AI 回应绿、插件结果紫、分组圈虚线），一眼看清画布被铺成什么样。
- **视口框**：地图上用一个琥珀色方框标出“当前看的是哪一块”，画布平移或缩放时方框实时跟随，但不重画整张地图。
- **点 / 拖跳转**：点地图任意位置，画布立刻把那里移到视口中心；按住拖动则连续平移，松手后地图重新对齐范围，视口框不会跑出地图。
- **不打架**：地图区域内拖动只移动画布，不会带动卡片或触发框选；底部固定输入条会盖住画布下沿，地图自动抬到它上方，始终点得到。
- **开合与适配**：画布工具抽屉里“缩略图导航 / 隐藏缩略图”一键开合，地图自身也有“隐藏”；三套主题、中英文词条、390px 窄屏均实测通过，控制台无报错。
- **只读**：小地图只读取卡片位置与视口数值，不改坐标、不写项目文件。

## 上一阶段：画布框选与分组（v0.36.0，2026-12-21）

> **English brief** — Drag with **Shift** (or turn on the “Marquee” button) on empty canvas to rubber-band select several cards; a bottom bar shows how many are picked and offers **Group them** / **Clear selection**. A group is a dashed box with a title bar that holds its members: press the title bar to move the whole group, **Collapse** to hide the members and leave only the header, **Ungroup** to remove the box without touching the cards. Groups never change card content or coordinates, and the board keeps working in Chinese/English and in light / dark / high-contrast themes.

本轮（v0.36.0）让画布能“成批”操作卡片：

- **框选**：按住 `Shift` 在空白处拖动即可拉框；也可以点工具栏“框选”打开常开模式。框中的卡片描一圈琥珀色边框，画布底部浮出“已选 N 张卡片”操作条。
- **建分组**：一次点击把选中的卡片收进一个虚线分组框，标题自动编号（分组 1、分组 2…），框上显示成员数量。
- **整组拖动**：按住分组标题条拖动，组框和组内卡片一起走，松手一次性存坐标。
- **收起 / 展开**：收起后组框只留标题条，成员卡片隐藏，画布更干净；展开恢复原样（收起状态存在项目里，刷新仍保持）。
- **解散**：只删掉分组框，卡片原样保留。
- **边界处理**：一张卡片只属于一个分组（再次建组会自动退出旧组）；卡片被删除时自动从分组里摘掉，成员不足两张时分组自动消失；一键整理会清掉手动分组框（卡片照常重排）。
- **只读保护**：分组只存位置、尺寸和成员 id，不碰卡片内容；卡片坐标仍由卡片自己保存。

## 更早：画布流程节点 + 统一节点检查器（v0.35.0，2026-12-21）

> **English brief** — The canvas now projects the nine workbench steps and every finished deliverable as **read-only nodes** in a slim flow rail above the canvas, plus a **unified node inspector** on the right. Clicking a step or output node shows its type, source, status, confirmation record, the files that step actually produced and the opinion cards attached to it, with one-click jumps to the workbench or to the relevant canvas card. The rail can be collapsed to a single “Flow 0/9” chip; both panels work in Chinese/English, in light / dark / high-contrast themes and at 390px width. The projection only reads project files — nothing is written, and card coordinates are never touched, so existing boards keep their layout.

上一轮（v0.35.0）把“工作台步骤 + 已出成果”搬上画布，并统一了节点详情：

- **流程节点带**：画布顶部一条可收起的节点带，上排 9 个步骤节点（`01 解读任务书` …），下排是已经存在的成果节点（HTML 成果页 / 汇报 PPTX / 无限画布 …）；节点颜色跟状态走（已确认绿、待确认琥珀、否决/失败红、未开始灰），有成果的步骤带一个绿点。
- **只读投影**：后端新增 `studio/board_nodes.py`，只读项目文件算出节点（步骤状态、真实产出文件、成果链接），随 `/board` 接口的 `flow` 字段下发；不写项目文件、不改卡片坐标，已有画布布局不受影响。
- **统一节点检查器**：右侧浮层（不额外占画布宽度），分“类型 / 来源 / 状态 / 产出 / 确认时间 / 确认备注”，再列出“这一步产出的文件”“挂在画布上的意见”，底部给“去工作台处理这一步 / 定位相关意见 / 打开成果 / 看来源步骤”。
- **定位与高亮**：点待确认事项或“看节点”，自动选中对应步骤节点并打开检查器；点“定位”会平移画布到对应卡片并闪一下。
- **不再重复**：左侧“项目步骤进度”只保留进度条与统计，步骤明细交给画布节点带，一屏内不重复两遍。
- **适配**：三套主题、中英文词条、390px 窄屏（节点带横向滚动、检查器改到底部上方）均实测通过，控制台无报错。

## 更早：自定义侧栏 Logo（v0.34.0，2026-12-21）

> **English brief** — The sidebar logo is now user-customisable: click the brand mark to pick any image, it is downscaled to 128px in the browser and stored on this machine at `settings/brand/` (not in the repo, `settings/` is git-ignored), so it survives reloads and browser restarts. Right-click the mark to restore the default “K”. The picker accepts PNG/JPG/WebP, rejects non-images and files whose decoded size exceeds 512KB, and the tooltip plus screen-reader label follow the UI language. Collapsed mode keeps the same 40px square, so the icon-only rail stays tidy.

上一轮（v0.34.0）**品牌标识可自定义**：

- **入口**：侧栏左上角 Logo 就是一个按钮——单击选图、右键恢复默认、Tab 聚焦后回车同样可以更换，提示文案随中英文切换。
- **处理**：选中的图片在浏览器内等比缩到最长边 128px 再存 PNG（测试图从 640px 压到 2.8KB），避免大图拖慢加载。
- **存储**：后端新增 `studio/brand.py` 与 `/api/brand`、`/brand/logo`，图片落在本机 `settings/brand/logo.*`（该目录已在 `.gitignore`）；刷新、换浏览器都还在，重装或清空 `settings/` 才回到默认。
- **校验**：只接受 PNG / JPG / WebP 的 `data:image` 数据，解码后 ≤512KB，非法数据返回 400；恢复默认会清空文件。
- **形态**：展开与收起状态都用同一个 40×40 圆角方块铺满（`object-fit: cover`），收起后图标栏仍然整齐。

## 上一阶段：侧栏可收起 + 底部固定输入条（v0.33.0，2026-12-21）

> **English brief** — The sidebar can now collapse to an icon-only rail (76px wide, icons centred, animated) and the global AI input is a floating bar pinned to the bottom of the viewport, above page content and unaffected by scrolling. The collapsed/expanded choice is remembered in `localStorage` (`kbitai.nav`) and restored before first paint, so reloads keep the user’s layout. Both behaviours adapt to narrow screens: below 820px the sidebar becomes a top bar where collapsing only hides labels, and the dock spans the full width. Chinese/English labels, tooltips and `aria` attributes switch with the UI language.

本轮（v0.33.0）**布局可用性改造**：

- **侧栏可收起**：收起按钮做成品牌行右端的小图标（26×26，`«` / `»` 两个方向，不额外占一行）；收起后宽度固定 76px，Logo 居中、按钮落在 Logo 下方、导航只留图标并逐个居中，宽度、内边距、间距与文字透明度同步过渡（0.22s）。
- **画布吃满宽度**：画布页取消 1260px 内容上限（其他页面仍保留可读宽度），收起侧栏后回收的空间全部给画布——1920 宽屏下画布从 1324px 增至 1496px，修正前收起态只有约 992px、右侧空出约 500px；输入条与画布等宽。
- **底部固定输入条**：统一 AI 输入改为 `position: fixed` 悬浮在视口底部，层级 60（低于弹窗 / 收件箱 / 命令面板），左侧边距随侧栏宽度联动，正文滚动时位置不变；正文底部预留留白，最后一块内容不会被遮住。
- **状态本地记忆**：收起 / 展开写入 `localStorage`，并在首屏脚本中提前恢复，刷新不会出现“先展开再收起”的闪动。
- **响应式**：820px 以下侧栏是顶部横排，收起只隐藏文字、不缩窄整行；输入条改为通栏。浅色、深色、高对比三套主题与中英文均同步适配。

## 上一阶段：统一项目画布入口（v0.32.0，2026-12-21）

> **English brief** — The project canvas is now the default creation entry. Each project keeps one canvas and one unified input for questions, change requests, AI image generation, and step confirmation or rejection. Requests are routed to existing capabilities automatically, with specialist override available. Flow/output management and the specialist team remain accessible; no legacy page or execution engine was removed. The local router passes all 116 regression cases. This is the entry-layer stage, not the later typed-node DAG or artifact-versioning stage.
>
> 验收报告：[V1 全链路联调与验收报告](computer:///e:/works/Aidev/kbitai-arch-studio/docs/v1-acceptance-report.html) —— 16 项逐条判定、实测数字、已修问题与已知限制。

本轮（v0.32.0）完成**统一输入与前端交互入口重构**：

- **项目画布成为默认入口**：一个项目一张画布，可直接新建、切换项目；不再要求先进入工作台。
- **一个输入条驱动现有能力**：自动区分专业问答、画布意见、AI 生图、确认 / 否决；专业问答和意见均形成画布卡片，生图结果直接铺上画布，确认后继续原流程。
- **自动匹配，也可手动指定**：本地规则路由不依赖模型，默认自动选择专业；画布保留专业下拉框作为手动覆盖。96 条调词语料与 20 条验证语料回归均通过，验证语料参与过规则迭代，不作为外部专业准确率证明。
- **管理入口保留且更明确**：“流程与成果”负责步骤、确认、日志和交付，“专业团队”负责历史对话、纪要和约束；画布的“步骤与确认 / 成果管理”可一键直达对应页签。
- **实施边界清晰**：复用现有项目、任务、画布与模型接口；本阶段不包含完整 DAG、类型化端口、Artifact 版本谱系或局部重跑。

上一轮（v0.30.4）小改进：**界面去啰嗦**。侧栏“产品原则”卡与“新手引导（3 步）”按钮移除，`onboard.js` 首屏引导气泡随之退役（命令面板里的“重看新手引导”也一并去掉）；各页面的教学式横幅（“AI 仅作辅助”“画布由您主导”“知识库是设计依据”等）和卡片下方的长篇使用说明全部删除，空状态只留一句指引。保留不动的是功能性内容：状态徽标（AI 建议 / 已确认）、按钮、表单标签与输入提示、影响操作成败的条件提示（如“尚未配置文本模型”“10MB 以内”）、以及覆盖/恢复/删除时的风险确认文案。

> **English brief** — Decluttered UI. The sidebar “principles” card and the 3-step quick tour are gone (including its replay command in the palette), and every teaching-style banner and long how-to paragraph has been removed from all pages. Kept intact: status badges, buttons, form labels and placeholders, condition notices that affect whether an action works (no text model configured, 10MB limit), and risk confirmations for override / restore / delete.

上一轮（v0.30.3）小改进：**项目目录名更好读、不再撞名**。中文项目名原先可能被压缩成 `1`、`2`、`a` 这类极短目录名，既看不懂也容易撞；现在纯中文或碎片化的名字回退为 `proj-年月日-时分秒`，带英文的名字仍取英文部分（如 `retreat-2026`）。同名项目不再报“同名项目文件夹已存在”，而是自动追加 `-2`、`-3`；在接口里显式指定 `folder` 时仍按指定目录名建。已有项目目录不受影响。

> **English brief** — Project folder names are now readable and collision-free. Chinese-only names used to collapse into fragments like `1` or `a`; they now fall back to `proj-<timestamp>`, while names with Latin words keep a meaningful slug (e.g. `retreat-2026`). Duplicates get an automatic `-2` / `-3` suffix instead of an error, an explicitly supplied `folder` is still honoured, and existing project folders are untouched.

再上一轮（v0.30.2）小改进：**切语言不再丢按钮**。中文项目名原先可能被压缩成 `1`、`2`、`a` 这类极短目录名，既看不懂也容易撞；现在纯中文或碎片化的名字回退为 `proj-年月日-时分秒`，带英文的名字仍取英文部分（如 `retreat-2026`）。同名项目不再报“同名项目文件夹已存在”，而是自动追加 `-2`、`-3`；在接口里显式指定 `folder` 时仍按指定目录名建。已有项目目录不受影响。

> **English brief** — Project folder names are now readable and collision-free. Chinese-only names used to collapse into fragments like `1` or `a`; they now fall back to `proj-<timestamp>`, while names with Latin words keep a meaningful slug (e.g. `retreat-2026`). Duplicates get an automatic `-2` / `-3` suffix instead of an error, an explicitly supplied `folder` is still honoured, and existing project folders are untouched.

上一轮（v0.30.2）小改进：**切语言不再丢按钮**。切换 EN / 中文时外壳会整体重画，顶栏命令面板按钮（⌘K）原先直接绑在旧按钮上，切完语言就点不动；现改为事件委托（与主题按钮同一套做法），中英来回切后 ⌘K、收件箱、主题、导航、“更多”全部照常可用。同时修掉三处模块引用残留（`aigen.js` / `templates.js` / `refcards.js` 仍指向已移除的 `workspace.js`，会导致页面停在加载中）。

> **English brief** — Switching languages no longer kills buttons. The shell is repainted on every EN/中文 switch, and the command-palette button used to lose its listener with the old node; it now uses event delegation (same approach as the theme button). Palette, inbox, theme, navigation and the “More” menu all keep working after repeated switches. Also removed three stale imports that pointed at the deleted workspace.js and could leave the page stuck on “loading”.

再上一轮（v0.30.1）小改进：**项目删除入口**。切换 EN / 中文时外壳会整体重画，顶栏命令面板按钮（⌘K）原先直接绑在旧按钮上，切完语言就点不动；现改为事件委托（与主题按钮同一套做法），中英来回切后 ⌘K、收件箱、主题、导航、“更多”全部照常可用。同时修掉三处模块引用残留（`aigen.js` / `templates.js` / `refcards.js` 仍指向已移除的 `workspace.js`，会导致页面停在加载中）。

> **English brief** — Switching languages no longer kills buttons. The shell is repainted on every EN/中文 switch, and the command-palette button used to lose its listener with the old node; it now uses event delegation (same approach as the theme button). Palette, inbox, theme, navigation and the “More” menu all keep working after repeated switches. Also removed three stale imports that pointed at the deleted workspace.js and could leave the page stuck on “loading”.

上一轮（v0.30.1）小改进：**项目删除入口**。左侧项目卡右上角悬停出现“删除”，项目详情头部也有“删除项目”按钮；确认框会说明项目目录、图纸、汇报、对话与画布记录一并删除且不可恢复，并提示先到“更多 → 环境自检 → 数据备份与恢复”留底。删除时会先停掉该项目正在跑的任务并清理任务记录，再删目录，成功后项目列表即时刷新。接口为 `DELETE /api/projects/<pid>`，返回被删项目名与停掉的任务数。

> **English brief** — Projects can now be deleted from the UI: hover a project card for a “Delete” action, or use “Delete project” on the project page. A confirm dialog spells out that the folder, drawings, reports, chat and canvas records are removed too and cannot be recovered, and points to “Data backup & restore” first. Any running task for that project is stopped and its records cleaned up before the folder is removed.

本轮（v0.30.0）落地：

- **数据备份与恢复**：环境自检页新增“数据备份与恢复”。一键把项目、模型设置、自定义技能与模板、插件、知识库打成一个 zip（存在工作区 `backups/`，自动保留最近 10 份）；恢复只覆盖不删除，且恢复前自动再做一份安全备份，实测 613 MB 备份 → 删文件 → 恢复成功。
- **版本回看（覆盖保护增强）**：7 份文字成果（任务书解读、策略、纪要、比选、A/B/C 方案说明）每保存一次，上一版自动进历史（最多 10 版）；编辑框下方列出历史版本，点一下载入即可回看与恢复，仍可一键“恢复 AI 原版”。
- **PDF 与网址导入**：知识库支持 `.pdf`（本地 pypdf 解析，扫描件会明确提示）；新增“从网址取回正文”（只取文字、20 s 超时、4 MB 上限、4 万字截断）。
- **重复导入不重复**：同一份资料再次导入会被拦下并说明上次入库时间与卡片数；只有“自动入库”才触发判断，谨慎模式与自检不受影响。
- **自定义技能真正生效**：已确认的自定义技能会写入 AI 对话上下文（按技能名与步骤简述），AI 会主动建议按它执行，可随时停用或删除。
- 新增后端模块 `studio/backup.py`（备份/恢复）、`studio/webimport.py`（网页取正文）、`studio/kbdedupe.py`（重复导入判断）；`studio/overrides.py` 增加历史版本；新增接口 `GET/POST /api/backups`、`POST /api/backups/<name>/restore`、`DELETE /api/backups/<name>`、`GET/POST /api/projects/<pid>/overrides/<key>/history[/<name>]`、`POST /api/kb/from-url`。

上一阶段（v0.29.0）交互瘦身 P2：

> **English brief** — Imported material lands complete cards straight in the knowledge library (marked “AI suggestion (pending)”) with a one-click undo; incomplete cards stay as drafts and can be ticked in bulk. The interface ships three themes — light, dark and high contrast — switched from one top-bar button, remembered on this machine, and readable on every page.

P2 三项：

- **导入资料默认入库**：粘贴文字、选文件或整个文件夹导入后，够完整的卡片直接进知识库并标“AI 建议（待确认）”，不用再逐条确认；页面顶部出现“已自动入库 N 条 · 撤销本次入库”，点一下就能整批撤回。
- **不够完整的留草稿**：置信度低（例如规范条文截图，需核对原文）或摘要/标题太短的卡片仍留作草稿，由您细看后再确认，不会悄悄进库。
- **草稿批量确认**：草稿列表顶部新增批量操作条——每张草稿左上角可勾选、支持“全选”，实时显示“已勾选 N / M 条”；勾选后点“确认所选入库”或“删除所选”一次处理完，未勾选时按钮置灰，处理中显示“处理中…”。
- **看得清这次处理哪几条**：被勾选的草稿整卡高亮（浅色底 + 左侧色条），不必担心误确认。
- **单条出错不影响其他**：批量确认逐条复用单条逻辑，类别或标题为空的草稿只让该条失败，提示“已确认 N 条；M 条失败（多为类别或标题为空，请单独处理）”，其余照常入库。
- 新增后端模块 `studio/kb_batch.py`（批量确认/删除草稿）、`studio/kb_auto.py`（自动入库规则与一键撤回）与接口 `POST /api/kb/drafts/confirm-batch`、`POST /api/kb/drafts/discard-batch`、`POST /api/kb/entries/revoke`；导入接口支持 `drafts_only: true` 的“只看草稿”谨慎模式；中英词条同步补进 `i18n_dict_kb.js`。
- **深色 / 高对比主题**：顶栏新增 `◐` 一键切换“浅色 → 深色 → 高对比”，按钮直接显示当前主题名（英文界面下是 Light / Dark / High contrast），选择记在 `localStorage`（键 `kbitai.theme`），刷新、重开浏览器都保持；切语言后按钮依旧可点（事件委托，不依赖外壳重画）。
- **深色不只换底色**：工作台步骤卡、任务日志、确认框、知识库草稿、AI 员工对话、协作画布卡片、模型 / 技能 / 插件 / 自检页逐类兜住——白底换面板色、米色提示底换深咖啡色、状态色（运行 / 待确认 / 完成 / 失败）各给一套深色配色，画布网格与分区框同样变暗，不会出现“深色里冒白块”。
- **高对比照顾弱视与投屏**：白底黑框、去掉全部阴影、字重加深、键盘焦点加 3px 黑描边，主按钮反相为黑底白字，侧栏纯黑；正文对比度到 21:1，投屏或强光下也能看清。
- 新增前端模块 `studio/web/theme.js`（59 行：读取记忆、循环切换、同步按钮文案）与 `studio/web/theme.css`（286 行：两套主题的变量与组件覆盖），`index.html` 多引一张样式表；`styles.css` 不动，浅色维持原样。

P1 五项（v0.25.0 ~ v0.26.0）已完成，路径变化：

- **导航 8 项 → 5 项**：一级只留工作台 / AI 员工 / 协作画布 / 知识库 / 更多；模型设置、技能清单、插件、环境自检收进“更多”二级，停在二级页面时自动展开；旧链接 `#models` / `#skills` / `#plugins` / `#doctor` 仍可直接打开。
- **Ctrl / ⌘ + K 一步直达**：命令面板汇总 8 个页面、所有项目与 5 个常用动作（新建项目、看 AI 的成果、处理下一个待确认、打开收件箱、切换语言）；输入关键词 → ↑↓ 选择 → Enter 执行，Esc 关闭，顶栏留 `⌘K` 入口按钮。
- **画布卡片 8~9 步 → 5 步**：默认“点评模式”每张卡只留一个主操作（请 AI 回应 / 确认采用 / 就这张图提意见），编辑、删除、标为已解决、加为主创约束、交给某步都收进“⋯”；“确认采用并交给该步”把原来的“确认 → 选步骤 → 交办”合成一次点击；铺图、插件、一键整理、缩放收进右侧“画布工具”抽屉；需要全部按钮时打开“进阶模式”。
- **切语言不刷新页面**：切换 EN / 中文时还原外壳后按新语言重译，并重绘当前页；正在进行的任务与画布视图都不丢（v0.30.4 已移除新手引导，侧栏仅保留版本行）。

新增模块：`studio/web/palette.js`（命令面板）、`studio/web/board_card.js`（画布卡片分层渲染，从 `board.js` 拆出）；`onboard.js` 新手引导已于 v0.30.4 随引导功能一并移除。

顺带修掉一个词典老问题：动态句式原先用字符串替换、拿不到正则捕获组（`$1` 会变成字面量、函数式词条会拿到 offset），改为按匹配分组替换；`工作台等待确认（N）`、`已交办：X` 等句式因此恢复正确英文。自检现为 162 项，全部通过。

上一阶段（v0.24.0）交互瘦身 P0：新建一次点击即开跑（名称自动取任务书首行）、步骤卡内联确认、待我确认收件箱、工作台三分区与首屏“下一步”条。

再上一阶段（v0.23.0）界面中英双语：右上角“EN / 中文”一键切换并记住选择，词典以中文原文为键，缺词条自动回落中文；AI 回答、用户内容与运行日志保持原语言。

再上一阶段（v0.22.0）的意见闭环：工作台确认某一步后，交给该步的画布意见自动标为“已解决”，步骤的意见清单清空，任务日志记下关闭条数。

优化方案原文：[工作台交互与操作流程优化方案 v1](computer:///e:/works/Aidev/kbitai-arch-studio/docs/workbench-ux-optimization-v1.html) —— 7 章、14 项操作痛点、8 个可落地方案（P0、P1、P2 全部已落地）。

验收报告原文：[V1 全链路联调与验收报告](computer:///e:/works/Aidev/kbitai-arch-studio/docs/v1-acceptance-report.html) —— 16 项验收逐条判定、实测数字、本轮修掉的问题与已知限制（v0.30.0）。

主创设计师已确认“开工”。阶段 1（本地优先工作台底座 + 模型网关 + 分步确认）已用示例任务书完整跑通 9 个步骤并通过验证；同时启动阶段 2 第一批：AI 员工角色卡与对话。计划文档与对齐结论见：

- [项目开发计划 V0.3 原则对齐稿（Word 版）](computer:///e:/works/Aidev/kbitai-arch-studio/项目开发计划_v0.3.docx)
- [项目开发计划 V0.3 原则对齐稿（Markdown 源稿）](file:///e:/works/Aidev/kbitai-arch-studio/项目开发计划_v0.3.md)
- 核心定位：应用是 **AI 辅助助手**，绝不替代用户决策；关键结论与方案均标“AI 建议”，用户确认后生效；画布以人机协作为核心；所有 AI 内容可编辑、可覆盖（详见计划 1.6、3.8）。
- 计划要点：8 个阶段（0~7）、约 12 周净开发 + 1 周春节/机动缓冲、P0/P1/P2 优先级、18 条风险应对、16 条最终验收项。

### 本地工作室（阶段 1 已验证 + 阶段 2 首批）

启动方式（仅在本机运行，不对外网开放）：

```powershell
python studio.py            # 自动打开浏览器，默认 http://127.0.0.1:8765/
python studio.py --port 8766 --no-browser
python -m studio.selftest   # 当前自检 392 项，全部通过
```

备份与恢复在页面里操作：侧栏“更多 → 环境自检 → 数据备份与恢复”，点“立即备份”即可；备份文件在工作区 `backups/`（不进 Git，保留最近 10 份），恢复前会自动再做一份安全备份。

已完成的第一批功能：

- **本地工作台**：项目列表、新建项目（粘贴任务书或载入示例任务书）、项目详情与成果预览（PPTX / HTML / 无限画布 / 比选说明等一键打开）、项目删除（列表卡右上角与详情头部均可删，删除前先停掉该项目的任务）。
- **分步执行与确认闸门**：把 V1 全流程登记成 9 个小步骤；其中解读任务书、设计策略、主创讨论、方案与比选、汇报文件 5 个关键步骤完成后会停下来等待确认。全部 AI 结论先标“AI 建议（待确认）”，用户点确认后才继续并变为“已确认（用户）”；可填写确认意见、否决并停止、或中途停止任务。
- **模型设置**：支持 OpenAI 兼容接口（OpenRouter、主流厂商兼容地址、本地 Ollama 等）；API Key 用 Windows 系统加密（DPAPI）保存在本机 `settings/`（不进 Git），界面只显示尾号；支持测试连接、设为默认、删除。断网或无模型时仍可用 V1 离线引擎出图。
- **环境自检页**：检查 Python、Pillow、浏览器、ffmpeg、知识库、本机加密与模型配置状态。
- **模块拆分**：`studio/` 下按路径、存储、加密、模型网关、项目、会话、技能、任务、服务、自检拆成小模块；入口为 `studio.py`。备份与恢复在 `studio/backup.py`，网页取正文在 `studio/webimport.py`，重复导入判断在 `studio/kbdedupe.py`，文字成果的人工覆盖与历史版本在 `studio/overrides.py`；统一输入的本地路由在 `studio/router.py`，配套回归语料在 `studio/router_corpus.py`；画布模板节点与真实排版记录同步在 `studio/board_template.py`，技能节点的手动单步运行入口在 `studio/board_skill.py`，成果只读节点与导出在 `studio/board_output.py`，圈注区域的校验与位置说明在 `studio/board_region.py`，圈选区域的局部放大（裁图挂卡）在 `studio/board_zoom.py`，圈选区域直接局部重绘在 `studio/board_redraw.py`，AI 先回执再执行在 `studio/board_receipt.py`，画布撤销/重做与操作历史在 `studio/board_history.py`，卡片箭头在 `studio/board_arrows.py`。
- **前端模块化（2026-12-21）**：`studio/web/` 由单个 2749 行 `app.js` 拆成多个 ES 模块，`index.html` 只加载 `main.js`：`core.js`（状态与公共工具）、`ask.js`（统一输入与动作调度）、`nav.js`（导航与页面切换）、`data.js`（数据加载）、`theme.js`（浅色 / 深色 / 高对比切换与记忆）、`workbench.js` / `templates.js` / `refcards.js` / `aigen.js`（工作台、模板重排、解读卡、AI 生图）、`team.js`（AI 员工与纪要）、`kb.js` + `kb_bind.js`（知识库视图与交互）、`skills.js`、`plugins.js`、`models.js`、`board.js` + `board_bind.js` + `board_zone.js` + `board_card.js` + `board_compare.js` + `board_lineage.js` + `board_assets.js` + `board_compose.js` + `board_region.js` + `board_arrow.js`（协作画布视图、交互、分区与侧栏、卡片分层渲染、并排比较、版本谱系、资产引用、就地提意见、圈选与局部放大、卡片箭头）、`palette.js`（命令面板）、`main.js`（入口）；样式拆出 `theme.css`（主题变量与覆盖）。单文件均 ≤500 行；静态服务已显式声明 `text/javascript`，确保浏览器能加载 ES 模块。
- **界面中英双语（2026-12-21，v0.23.0）**：右上角“EN / 中文”一键切换，选择记在 `localStorage`，刷新后保持。新增 `studio/web/i18n.js`（`t()` 文本翻译、`tx()` 整段模板翻译、`applyShell()` 外壳翻译）与 7 个词典（`i18n_dict_shell.js` / `_workbench.js` / `_board.js` / `_team.js` / `_kb.js` / `_ux.js` / `_ask.js`）；词典以中文原文为键，缺词条时自动回落中文，不会出现空白。服务端下发的中文（步骤名、角色卡、成果标签、预置版式）同样收录，AI 回答、用户内容与运行日志保持原语言。
- **端到端实测（2026-12-20）**：通过工作室接口从示例任务书跑完 9 步，5 个确认闸门（解读任务书 / 策略 / 主创讨论 / 方案与比选 / 汇报文件）逐一停下并确认，最终通过“交付完整性检查”：48 张图纸、15 张效果图、3 个视频、41 页 PPTX（70 个媒体）、HTML 成果页、7 泳道 56 卡片无限画布；实测后已清理临时测试项目。
- **阶段 2 首批 · AI 员工**：新增“AI 员工”页面，内置 9 个岗位角色卡（主创助理、知识管理员、策划与运营、总图与城市设计、功能与空间、形态与立面、景观与生态、结构与成本、表达与汇报），每张卡写明职责、强项与“不替用户拍板”的边界；可选择项目与 AI 员工对话，自动带入任务书要点、成果与确认状态作为上下文；每条 AI 回复统一标“AI 建议（待确认）”并留痕在 `studio/chat.json`，不会自动改动任何成果。
- **模型来源已接入本机（2026-12-21 更新）**：已通过“模型设置”保存 6 个来源，均实测连接成功——`OpenRouter · DeepSeek V4.1 Flash`（文本默认，`deepseek/deepseek-v4.1-flash-1214`）、`Agnes · 3.0 Pro`（文本备用，`https://apihub.agnes-ai.com/v1`）、`OpenRouter · Qwen4 识图`（看图默认，`qwen/qwen4-35b-a3b`，已用真实图片实测能正确描述画面）、`OpenRouter · Nemotron Super VL 识图`（免费看图备用）、`Agnes · 2.5 Flash 生图`（生成图片，`agnes-image-2.5-flash`，实测出图约十几秒）、`Agnes · 2.5 Flash 生视频`（生成视频，`agnes-video-2.5-flash`，720P；目前视频队列常满，接口只登记未做界面入口）。Google 直连 key 在本地区返回 HTTP 400 `User location is not supported for the API use`，Google 系模型经 OpenRouter 也返回 403 区域限制，故未接入；密钥只在本机用 Windows 系统加密保存在 `settings/models.json`（该目录不进 Git），界面仅显示尾号。默认模型上游限流时会自动切换备用模型（文本模型优先于看图备用模型）。已用真实模型实测“主创助理”对话，回复正常标注“AI 建议（待确认）”。
- **阶段 2 · 讨论纪要闭环**：AI 员工页面可把当前讨论一键整理成纪要草稿（标“AI 建议（待确认）”）；草稿可在页面直接修改，点“保存我的修改”只更新草稿；点“确认并写入项目”后才写入 `studio/decisions/minutes_*.md` 正式文件并标“已确认（用户）”，页面同时列出已确认纪要入口。确认前不会进入正式成果。
- **阶段 2 · 看图提建议（已接入收费低价视觉模型）**：AI 员工页面新增“看图提建议”按钮，可上传草图、参考图或当前成果图（JPG/PNG/WebP，10MB 内），视觉模型先描述画面，再从建筑专业角度给出建议，并列出需要主创确认的事项；图片保存在项目 `studio/uploads/`，对话中可看到缩略图。当前默认识图模型为 `OpenRouter · Qwen4 识图（收费低价）`（`qwen/qwen4-35b-a3b`，约 0.0001 美元/次）；免费视觉模型仍保留为备用。所有看图回复同样标“AI 建议（待确认）”，不会自动修改任何成果。自检已扩充到 43 项并全部通过。
- **阶段 4 · 图纸模板拆解与重排复用**：工作台“图纸模板拆解与重排复用”卡片：上传图纸/展板参考图，AI 拆出版式结构（左图右文、右图左文、上图下文、下图上文、左右各半）、标题样式、疏密、背景/文字/强调/卡片四个颜色、版式规则与复用提醒，标“AI 建议（待确认）”，可逐项修改、保存、删除；确认后进入模板库（`custom_templates/templates.json`）。之后选择已确认模板 + 项目里已有的图纸/效果图 + 可选标题副标题，点“按模板重排生成排版图”，由本地 Pillow 引擎真实合成 1600×1130 展板图（不覆盖原图，存 `studio/template_apps/`，标“AI 建议（待确认）”），可看大图、确认采用（变“已确认（用户）”）或删除。
- **阶段 4 首批 · 参考图 / 草图解读卡**：工作台项目详情下方新增“参考图 / 草图解读卡”；选择图片（JPG/PNG/WebP，≤10MB）并选类型（参考图/草图/成果图）、填名称与补充说明，AI 用看图模型拆解为可编辑卡片：AI 看到了什么、可借鉴要点、不要照搬/避免、如何应用到本项目、待您确认的问题。生成后标“AI 建议（待确认）”，所有字段可手动修改、保存、删除；点“确认采用这张卡”后标“已确认（用户）”，自动带入 AI 对话上下文（必须遵守），并可在确认前先改。解读卡会遵守已设置的主创约束（如不沿用高层塔楼），冲突内容会放入“避免”。图片和卡片保存在项目 `studio/uploads/`、`studio/refcards.json`。
- **阶段 2 · 文字成果人工编辑/覆盖**：工作台“成果预览”里的文字成果（任务书解读、设计策略、主创讨论纪要、方案比选说明）带“编辑 / 覆盖”按钮；打开后可手动修改，保存后生成用户覆盖版并标“已确认（用户）”，成果预览优先打开您的版本；原始 AI 版本仍保留，可随时点“恢复 AI 原版”。覆盖版单独保存在项目 `studio/overrides/`，AI 重跑不会静默覆盖您的手动修改。
- **阶段 2 · 主创已确认约束**：AI 员工页面可选择项目后随时补充/删除“主创已确认约束”（标“已确认（用户）”），例如“参考图只借鉴材质、灯光和屋顶绿化，不沿用高层塔楼体量”；约束立即生效并自动带入 AI 对话上下文，AI 必须遵守、不得违背。约束保存在项目 `studio/intents.json`，可逐条删除。
- **阶段 3 首批 · 知识库页面**：左侧新增“知识库”，统计 47 条起步知识与 8 个类别；支持搜索、按类别筛选、新增、编辑、删除。可粘贴文字、选择 `.md / .txt / .docx / .pdf` 文件，或粘贴网址取回网页正文（v0.30.0 新增 PDF 解析与网址导入；扫描件 PDF 会明确提示需 OCR），AI 整理成 1~5 张“AI 建议（待确认）”知识草稿卡片，每张卡片可先手动修改、保存、删除，点“确认入库”后才写入正式知识库；直接新增/修改/删除会立即生效。
- **阶段 3 · 技能生成**：技能清单页底部新增“技能生成”，用一句话描述想要的新技能（如“检查无障碍设计要点并输出清单”），AI 生成技能草案（名称、用途、适用时机、需要您提供、执行步骤、交付物、规则与边界），标为“AI 建议（待确认）”，所有字段可手动修改；确认后加入“我的自定义技能”（标“已确认（用户）”），可随时删除。已确认的自定义技能保存在 `custom_skills/custom_skills.json`；自动执行将在技能接入工作流后启用。
- **AI 生图（试用，v0.19.0）**：工作台项目详情下方新增“AI 生图（试用）”卡片：选画幅（1024×1024 / 1536×1024 / 1024×1536 / 1344×768）、填补充说明与提示词，点“生成图片”由“生成图片”类模型出图（当前为 `Agnes · 2.5 Flash 生图`，实测不扣额度、十几秒出图）。图片存进项目 `studio/ai_images/`，条目记在 `studio/ai_images.json`，统一标“AI 建议（待确认）”；可看大图、确认采用（变“已确认（用户）”）、删除（连同图片文件一起清理），不会自动替换正式成果图纸。新增小模块 `studio/aigen.py` 与前端模块 `studio/web/aigen.js`；接口 `GET/POST /api/projects/<pid>/ai-images`、`POST .../ai-images/<id>/confirm`、`DELETE .../ai-images/<id>`。**视频**：`agnes-video-2.5-flash`（720P）已登记进“模型设置”，接口目前常返回 503 `video queue is full`，且 2.5/3.0 预览版分别需要 0.2 / 0.4 美元额度（账户余额 0.099 美元），故本轮只登记、未做界面入口。
- **关于 AI 生图**：OpenRouter 上的生图模型（Google / OpenAI 系列）在本地区返回 403 区域限制，不可用；线上生图改走 Agnes（`agnes-image-2.5-flash`）。方案图纸、效果图与演示视频仍由本地离线绘图/视频引擎生成，稳定且无模型费用；AI 生图只作方案气质参考。
- **阶段 5 · 意见闭环（v0.22.0）**：工作台确认某一步后，挂在这一步上的画布意见会自动标为“已解决”（卡片变为已解决样式并注明“工作台已确认：某步”），该步骤的意见清单同时清空，任务日志追加“已把画布上 N 条相关意见同步标为已解决”。否决某一步时不自动关闭意见，避免把没处理的问题当已解决。确认后工作台会重新拉取意见清单，不会残留过期提示。
- **阶段 5 · 画布意见直连工作台（v0.21.0）**：意见卡底部新增“步骤下拉 + 交给这个步骤”，把这条意见挂到工作台的某一步；卡片上显示蓝色“已交给工作台：某步”并可一键撤回。工作台该步骤卡出现“来自画布的意见 N 条”（含关联图名），等待确认时确认框会自动预填这些意见（可改写后再确认）。另加“加为主创约束”：把意见（连同关联图名）写入主创约束清单，之后所有 AI 对话必须遵守。接口新增 `POST /board/cards/<id>/dispatch`、`/undispatch`、`/to-intent` 与 `GET /projects/<pid>/step-notes`；数据存 `studio/step_notes.json`，删除意见卡时自动清理。
- **阶段 5 · 无限画布 2.0（v0.20.0）**：协作画布升级成“看成果 → 提意见 → 确认 → 继续”的一站式工作台。① **意见卡可关联图纸/成果**：意见框下方新增“关联图纸 / 成果（可选）”下拉，也可在图片卡上点“就这张图提意见”自动关联；关联项会显示成蓝色标签，可一键取消。请 AI 回应时，关联信息（图名 + 项目内路径 + 文字成果前 800 字摘录）会自动带入提示词，AI 必须针对这张图说明改哪里、怎么改；关联路径只允许项目内真实文件，越权路径直接拒绝。② **按方案分区 + 一键整理**：工具栏新增“一键整理（按方案分区）”，后端按卡片的关联图纸路径（`directions/A|B|C/`、`A_xxx.jpg` 等）或标题里的“方案 A/B/C”判定所属方案区，把意见卡与其 AI 回应相邻排布、同行排满即换行，从 A → B → C → 综合与待归类纵向分区摆放，互不重叠；画布上以虚线分区框 + “方案 A · N 张”标签显示，刷新后仍在。③ **右侧工作台侧栏**：显示项目步骤进度条（已出成果 / 已确认步数 + 9 步状态点）与“待确认事项”（待确认的 AI 建议、未解决的意见卡、工作台待确认步骤数量），点条目可把对应卡片居中并高亮，工作台待确认可一键跳转。接口新增 `POST /api/projects/<pid>/board/layout`，`GET /api/projects/<pid>/board` 及各画布写接口统一返回 `zones` 分区框；新增后端模块 `studio/board_layout.py`（分区判定与排布算法）与前端模块 `studio/web/board_zone.js`（分区背景与侧栏）。自检 140 → 148 项全部通过（新增关联图纸、越权拒绝、分区整理、分区框刷新保持等断言）。
- **阶段 5×6 · 协作画布插件面板（v0.18.0）**：协作画布工具栏新增“插件面板（数量）”按钮，展开后列出当前已启用且健康的插件及各自权限说明；点“运行：插件名”即在当前项目上试运行，结果作为一张“插件结果（仅供参考）”卡片自动放到画布下方，带蓝灰色标题栏与提示标签，与意见卡、AI 回应卡、图纸图片卡并排摆放。插件结果卡片可拖动保存位置、可点“编辑”手动修改文字、可删除；不会自动改动项目成果文件。插件在“插件”页被停用后，画布面板不再显示、直接请求也会被拒绝并提示“已停用”。接口：`POST /api/projects/<pid>/board/plugins/<plugin_id>/run`；`studio/board.py` 新增 `add_plugin_result`。
- **阶段 6 · 插件化起步（v0.17.0）**：左侧新增“插件”页。工作区 `plugins/` 目录下每个文件夹就是一个插件，里面有 `plugin.json`（编号、名称、版本、领域、说明、权限、入口文件）和入口脚本 `main.py`（提供 `run(context)` 函数）。把插件文件夹放进 `plugins/` 后刷新页面即可出现，不用改主程序；页面会显示每个插件的用途、声明的权限、所在文件夹和健康状态（清单缺失或损坏、入口文件缺失都会明确提示）；可随时启用/停用，停用后不会被调用；可选择一个项目“试运行”，结果显示在页面上，只读参考、不改成果文件。附示例插件 `plugins/drawing-checklist/`（建筑图纸交付清单）：按项目目录核对 10 项成果是否已有，并给出小结。接口：`GET /api/plugins`、`POST /api/plugins/<id>/toggle`、`POST /api/plugins/<id>/run`；启停状态存本机 `settings/plugin_state.json`（不进 Git）。新增小模块 `studio/plugins.py`。后续可扩展：画布插件面板、插件上传安装包、权限更细的约束。
- **AI 知识库 · 上传图片生成知识草稿（v0.16.0）**：知识库导入区新增“上传图片生成知识草稿”：可选图片类型（参考图 / 意向图 / 规范条文截图）、填写补充说明（可选，如“只借鉴材质与屋顶绿化，不沿用高层塔楼体量”），支持 JPG / PNG / WebP（10MB 内）。看图模型只提炼图片上看得到的内容，生成 1~2 张可编辑的“AI 建议（待确认）”草稿并显示缩略图；规范条文截图会自动在摘要里加“数字与条件请与规范原文核对，正式条款以原文为准”并把可信度标为低。草稿可照常改内容、选文件夹，确认入库后缩略图挂在知识条目左侧，点图可看大图；删除知识会一并清理图片，作废草稿也会清理对应图片。图片只存本机 `settings/kb_images/`（不进 Git），对应关系存 `settings/kb_images.json`。新增小模块 `studio/kbimages.py` 与接口 `POST /api/kb/drafts/from-image`、图片访问 `/kb-images/<文件名>`。下一轮可继续：阶段 6 插件化，或无限画布 2.0 深化。
- **AI 知识库 · 专题文件夹与整文件夹导入（v0.15.0）**：知识库页面新增“专题文件夹”：可新建顶层或第二层文件夹（最多两层，如“本地规范 / 退线”）、改名、删除（删除文件夹不删知识，里面的知识回到上一级或未分组）；可点击文件夹筛选，与原有 8 大类别、搜索同时使用；新增或编辑知识时可选择“所属文件夹”，已有知识也能随时移动。导入区新增“选择文件夹导入”：一次选整个资料文件夹，自动读入其中的 .md / .txt / .docx（一次最多 20 份，PDF 仍提示另存、图片暂不支持），逐份由 AI 整理成“AI 建议（待确认）”草稿并标出来源文件名与所属文件夹，页面显示处理进度；草稿可改类别、内容与“确认后放入文件夹”，确认后才入库。原有 47 条知识默认在“未分组”，不受影响。专题文件夹数据保存在 `.trae/skills/arch-concept-design/knowledge/kb_folders.json`。
- **阶段 5 · 画布确认的建议进入后续对话（v0.14.0）**：您在协作画布上对 AI 回应点“确认采用”后，卡片会标注“已带入后续 AI 对话”，这条建议会自动作为“主创已确认”的依据带入之后与 AI 员工的对话、看图建议和画布上的新回应（AI 必须遵守）；如果取消确认或删除，就不再带入。配合原有的主创约束、参考解读卡、知识库，形成“提意见 → AI 回应 → 您确认 → 后续 AI 继续遵守”的完整闭环。
- **阶段 5 · 画布铺展图纸与效果图（v0.13.0）**：协作画布工具栏新增“添加项目图纸/效果图”，展开后可从项目已有图纸、效果图中多选（按住 Ctrl/Shift，一次最多 12 张）铺到画布上，自动按图片真实比例排成卡片、自动排在现有卡片下方，不拉伸、不改原图。图片卡可拖动位置并自动保存、点“看大图”查看原图、点“就这张图提意见”自动在意见框填入“关于《图名》：”并定位到输入框，随后可请 AI 员工回应；图片卡也可删除。
- **阶段 4 增强 · 模板更好用了（v0.12.0）**：① 新增 3 个系统预置版式（左图右文、上图下文、左右各半），不依赖模型识图、离线可直接套用，在“选择模板”里与已确认模板并列可选；② 重排表单新增“说明要点”（每行一条），填写后排版图的说明区会显示您的文字（上图下文版式自动分两栏），不填写则沿用模板自带规则与复用提醒；③ 图片选择支持多选（按住 Ctrl/Shift，一次最多 10 张）批量重排，标题自动加序号；④ 已确认模板支持“编辑模板”并保存修改（仍为“已确认（用户）”，标明含手动修改），不必删除重建。
- **阶段 5 首批 · 协作画布（v0.11.0）**：左侧新增“协作画布”。选择项目后可在画布下方写下意见/修改要求，点“添加意见卡并请 AI 回应”（或只添加意见卡），画布上生成“用户提出”意见卡；点卡片上的“请 AI 回应”，对应 AI 员工会结合项目任务书、主创约束、参考依据和成果状态给出分点回应，生成标为“AI 建议（待确认）”的回应卡并连线到意见卡。画布支持拖动空白处平移、滚轮或按钮缩放、复位视图、拖动卡片顶部移动卡片并自动保存位置；意见卡可编辑、标为已解决/重新打开、删除（会同时删除它的回应）；AI 回应卡可编辑、确认采用（变“已确认（用户）”，不会自动改动正式成果）、删除。数据保存在项目 `studio/board.json`。自检已扩充到 92 项并全部通过。

下一步：项目删除入口（v0.30.1）与语言切换按钮重绑（v0.30.2）都已补上，V1 已按 16 项验收通过并收口。随后进入 V2 规划（插件市场、多人协作与更细的权限）。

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
| 标准化汇报 PPTX（41 页） | [design_report.pptx](computer:///e:/works/Aidev/kbitai-arch-studio/projects/riverfront-creative-center/presentation/design_report.pptx) |
| 离线网页成果展示页 | [report.html](computer:///e:/works/Aidev/kbitai-arch-studio/projects/riverfront-creative-center/presentation/report.html) |
| 无限画布（可拖拽/标注/缩放） | [canvas/index.html](computer:///e:/works/Aidev/kbitai-arch-studio/projects/riverfront-creative-center/canvas/index.html) |
| 方案比选说明 | [comparison.md](computer:///e:/works/Aidev/kbitai-arch-studio/projects/riverfront-creative-center/comparison/comparison.md) |
| 推荐方案 A 说明 | [summary.md](computer:///e:/works/Aidev/kbitai-arch-studio/projects/riverfront-creative-center/directions/A/summary.md) |

### 三个设计方向

| 编号 | 方案名 | 核心思路 | 演示视频 |
| --- | --- | --- | --- |
| A | 曲水云院（推荐） | 低层围合院落 + 中央水院 + 月洞门，白墙木格栅灰瓦的新江南气质 | [A 视频](computer:///e:/works/Aidev/kbitai-arch-studio/projects/riverfront-creative-center/directions/A/film/design_film.mp4) |
| B | 双翼叠台 | 南北双翼板式 + 退台露台 + 中央下沉花园与连桥，云白铝板的现代气质 | [B 视频](computer:///e:/works/Aidev/kbitai-arch-studio/projects/riverfront-creative-center/directions/B/film/design_film.mp4) |
| C | 创意聚落 | 多个小体量沿创意主街分布 + 口袋庭院，红砖与耐候钢的工业记忆 | [C 视频](computer:///e:/works/Aidev/kbitai-arch-studio/projects/riverfront-creative-center/directions/C/film/design_film.mp4) |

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
