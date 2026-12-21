// 本轮交互瘦身的词条：待我确认收件箱、下一步条、三分区页签、新建即开跑、步骤卡内联确认、折叠日志。

import { t } from "./i18n.js";

const exact = {
  // ---------- 收件箱 ----------
  "待我确认": "Awaiting me",
  "只有您确认后才会继续；这里汇总四类入口，点一条直接跳过去处理。": "Nothing moves forward until you confirm. Four sources are collected here — click one to jump straight to it.",
  "工作台等你确认这一步": "The workbench is waiting for your confirmation",
  "画布上还没标为已解决": "Still unresolved on the canvas",
  "AI 草稿（确认后生效）": "AI drafts (effective after confirmation)",
  "没有等你确认的步骤": "No step is waiting for you",
  "没有未解决的意见": "No unresolved opinions",
  "没有待确认的草稿": "No drafts to confirm",
  "知识库草稿": "Knowledge drafts",
  "模板草稿": "Template drafts",
  "技能草稿": "Skill drafts",
  "确认后才入库": "Enters the library after confirmation",
  "确认后才可复用": "Reusable after confirmation",
  "确认后才启用": "Enabled after confirmation",
  "AI 只提建议，最终由您拍板；关掉抽屉不会改变任何状态。": "AI only suggests, you decide. Closing this drawer changes nothing.",

  // ---------- 下一步条 ----------
  "下一步：": "Next: ",
  "AI 正在执行：": "AI is running: ",
  "等待您确认：": "Waiting for you: ",
  "全部完成，等待您拍板：": "All done, waiting for your call: ",
  "粘贴任务书就能开始；AI 每完成一步都会停下等您确认。": "Paste a brief to start; AI stops after every key step for your confirmation.",
  "（跑完会停下等您确认）": " (it stops for your confirmation when finished)",
  "确认后成果才正式生效。": "Outputs only take effect after you confirm.",
  "去确认这一步": "Confirm this step",
  "这个项目没有任务书文件": "This project has no brief file",
  "，只能查看已有成果；要跑全流程请新建项目。": ". You can review existing outputs; create a new project to run the full flow.",

  // ---------- 三分区 ----------
  "待办": "To do",
  "成果": "Output",
  "工具": "Tools",
  "每步完成后都会停下等您确认；所有结论先标“AI 建议（待确认）”，您确认后才生效。": "Every step pauses for your confirmation; conclusions start as “AI suggestion (pending)” and only take effect once you confirm.",
  "换项目点左侧列表；新建一次点击就能开跑。": "Switch projects from the left; a new project starts running in one click.",
  "还没有项目：粘贴任务书后一次点击就会开始；也可以直接用示例跑一遍。": "No projects yet: paste a brief and one click starts the run — or try the sample first.",
  "AI 的每条结论都会标为“AI 建议（待确认）”，需要您确认后才继续。": "Every AI conclusion is labeled “AI suggestion (pending)” and waits for your confirmation.",
  "还没有成果：先在“待办”页签点“开始全流程”，跑完后这里会出现图纸、汇报与画布入口。": "No outputs yet: hit “Start full flow” on the To-do tab; drawings, the deck and the canvas entry appear here afterwards.",

  // ---------- 新建即开跑 ----------
  "粘贴任务书，点一下“创建并开始”就开跑；项目名称留空会自动取任务书首行。任务书会保存在项目目录 inputs/brief.md。": "Paste a brief and hit “Create and start”. Leave the name empty to use the brief's first line. The brief is saved to inputs/brief.md.",
  "项目名称（可留空，自动取任务书首行）": "Project name (optional, defaults to the brief's first line)",
  "留空自动命名，例如：滨江创意文化中心": "Leave empty to auto-name, e.g. Riverside Creative Culture Center",
  "用示例任务书跑一遍": "Run the sample brief",
  "创建并开始": "Create and start",
  "请粘贴任务书，或点“用示例任务书跑一遍”": "Paste a brief, or click “Run the sample brief”",
  "载入示例…": "Loading sample…",
  "项目已创建，正在开始执行…": "Project created, starting the run…",

  // ---------- 步骤卡内联确认 ----------
  "等待您确认：这一步的建议": "Waiting for you: this step's suggestion",
  "确认后才会进入下一步；有问题可直接写在下面再确认，或用“否决并停止”终止任务。": "It only moves on after you confirm; leave notes below or reject to stop the task.",
  "确认 / 否决按钮就在上面那一步的卡片里；这里可以看日志、或直接停止任务。": "Confirm / reject sit in the step card above; here you can read the log or stop the task.",
  "首屏“下一步”条 + 三分区 + 待我确认收件箱 · v0.24.0": "Next-step bar + three sections + confirmation inbox · v0.24.0",
  "导航 5 项 + 画布分层 + 3 步引导 · v0.25.0": "Five nav items + layered canvas + 3-step tour · v0.25.0",
  "命令面板 + 导入自动入库 + 批量确认 · v0.28.0": "Command palette + auto intake + batch confirm · v0.28.0",
  "备份恢复与版本回看 · v0.30.2": "Backup, restore & version history · v0.30.2",

  // ---------- 项目页签与零碎文案 ----------
  "已有任务书": "Brief attached",
  "未带任务书文件": "No brief file",
  "还没有项目，点击“新建”开始第一个方案。": "No projects yet — click “New” to start your first scheme.",
  "还没有生成成果。": "No outputs yet.",
  "点上方的“开始全流程”，AI 每完成一个关键步骤都会停下来等您确认。": "Hit “Start full flow” above; AI pauses after every key step for your confirmation.",
  "全部步骤已完成，等待您拍板：": "All steps are done, waiting for your call: ",
  "核对图纸、汇报与指标后，点上方的“确认项目成果”即可生效（标记为“已确认（用户）”）": "Check the drawings, deck and metrics, then hit “Confirm project outputs” above to make them effective (marked “Confirmed (user)”).",
  "成果已由您确认生效": "Outputs confirmed by you and now effective",
  "如重新运行，需再次确认。": " Re-running requires a new confirmation.",
  "AI 正在按步骤执行，请稍候；结果仍为“AI 建议（待确认）”。": "AI is running step by step; results still count as “AI suggestion (pending)”.",
  "任务已被否决": "Task rejected",
  "执行失败：": "Run failed: ",
  "请先写下否决原因，方便后续调整": "Please write the reason before rejecting",

  // ---------- 新手引导与术语提示 ----------
  "更多": "More",
  "新手引导（3 步）": "Quick tour (3 steps)",
  "跳过引导": "Skip tour",
  "知道了": "Got it",
  "第 {n} / {total} 步": "Step {n} of {total}",
  "下一步": "Next",
  "第一步：看顶部这条“下一步”": "Step 1: read the “Next” bar on top",
  "它永远告诉您现在该做什么，点右边的按钮就行；流程、步骤名都不用记。": "It always tells you what to do now — just click the button on the right. No need to memorize the flow or step names.",
  "有想法：去协作画布写一条": "Have an idea? Write it on the canvas",
  "在画布任意位置写下意见，AI 员工按项目背景回应；回复都标“AI 建议（待确认）”，改、删、确认都由您。": "Write an opinion anywhere on the canvas; AI teammates answer with project context. Replies are labeled “AI suggestion (pending)” — you edit, delete or confirm.",
  "AI 的回复都汇总在铃铛里": "Every AI reply gathers in the bell",
  "点铃铛能看到所有等您确认的事，点一条直接跳到对应位置，不用自己找。": "The bell lists everything waiting for you; click one to jump straight there.",
  "为什么？": "Why?",
  "AI 给出的结论；只有您点“确认”之后才会生效": "An AI conclusion; it only takes effect after you confirm",

  // ---------- 命令面板（Ctrl / ⌘ + K） ----------
  "命令面板（Ctrl / ⌘ + K）": "Command palette (Ctrl / ⌘ + K)",
  "输入页面名、项目名或动作，例如：工作台 / 新建 / 待确认": "Type a page, project or action — e.g. workbench / new / confirm",
  "↑↓ 选择 · Enter 执行 · Esc 关闭": "↑↓ to move · Enter to run · Esc to close",
  "没有匹配项；试试“工作台”“新建”“待确认”。": "No match. Try “workbench”, “new” or “confirm”.",
  "页面": "Page",
  "项目": "Project",
  "动作": "Action",
  "新建项目": "New project",
  "看 AI 的成果": "Open AI output",
  "处理下一个待确认": "Handle next confirmation",
  "打开待我确认抽屉": "Open the confirmation inbox",
  "重看新手引导": "Replay the quick tour",
  "切换到中文界面": "Switch to 中文",
  "现在没有等您确认的事": "Nothing is waiting for your confirmation now",
};

const patterns = [
  [/^打开：([\s\S]+)$/, (m, n) => `Open: ${t(n)}`],
  [/^切换到项目：([\s\S]+)$/, (m, n) => `Switch to project: ${t(n)}`],
  [/^工作台等待确认（(\d+)）$/, "Awaiting your confirmation ($1)"],
  [/^画布未解决意见（(\d+) 条）$/, "Unresolved canvas opinions ($1)"],
  [/^知识库草稿 (\d+) 条$/, "Knowledge drafts: $1"],
  [/^模板草稿 (\d+) 条$/, "Template drafts: $1"],
  [/^技能草稿 (\d+) 条$/, "Skill drafts: $1"],
  [/^确认后才会进入下一步；已把画布上的 (\d+) 条意见预填到下面，可改后再确认。$/, "It only moves on after you confirm; $1 canvas opinions are pre-filled below — edit them first if needed."],
  [/^运行日志（(\d+) 行）$/, "Run log ($1 lines)"],
  [/^项目目录：(.+)$/, "Folder: $1"],
];

export default { exact, patterns };
