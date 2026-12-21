// 外壳与公共词条：品牌、导航、页面标题、状态标签、流程步骤与服务端固定标签。

const exact = {
  // ---------- 品牌与外壳 ----------
  "KbitAI Studio · AI 辅助设计工作室": "KbitAI Studio · AI-Assisted Design Studio",
  "建筑概念方案 · AI 辅助工作室": "Concept Design · AI-Assisted Studio",
  "产品原则": "Product principle",
  "AI 只做辅助，": "AI only assists,",
  "最终由您拍板": "you make the call",
  "所有关键结论与方案均标为“AI 建议”，您确认后才生效；画布和成果随时可改、可覆盖。": "Every key conclusion and scheme is labeled “AI suggestion” and only takes effect after you confirm; canvas and outputs stay editable and overridable at any time.",
  "画布插件面板：运行结果落到画布 · v0.18.0": "Canvas plugin panel: results land on the canvas · v0.18.0",
  "AI 建议（待确认）": "AI suggestion (pending)",
  "仅本机运行": "Runs locally only",
  "正在加载工作室…": "Loading studio…",
  "返回内容无法解析": "Unreadable response",
  "切换到中文界面": "Switch to Chinese UI",

  // ---------- 导航 ----------
  "工作台": "Workbench",
  "更多": "More",
  "AI 员工": "AI Team",
  "协作画布": "Collab Canvas",
  "模型设置": "Model Settings",
  "知识库": "Knowledge Base",
  "技能清单": "Skill List",
  "插件": "Plugins",
  "环境自检": "Self-Check",

  // ---------- 页面标题与副标题 ----------
  "AI 提建议、做执行；您来确认、修改与拍板。": "AI suggests and executes; you confirm, revise and decide.",
  "和 AI 员工讨论方案：它们只提建议，最终由您拍板。": "Discuss the scheme with AI teammates: they only advise, you decide.",
  "在画布任意位置写下意见，AI 员工按您的指令回应；您可随时改、确认或删除。": "Write opinions anywhere on the canvas; AI teammates respond to your instructions. Revise, confirm or delete at any time.",
  "用您自己的模型账号；密钥只在本机加密保存。": "Use your own model accounts; keys are encrypted and stored on this machine only.",
  "随时增删改查设计知识；导入资料由 AI 整理为建议卡片，您确认后才入库。": "Add, edit, search and delete design knowledge anytime; imported material is turned into suggestion cards that enter the library only after you confirm.",
  "把大流程拆成 9 个小步骤，可单独执行、单独确认。": "The full workflow split into 9 small steps, each runnable and confirmable on its own.",
  "不改主程序也能扩展：把插件文件夹放进工作区 plugins 目录即可出现，可随时启用、停用或试运行。": "Extend without touching the main program: drop a plugin folder into the workspace plugins directory, then enable, disable or dry-run it anytime.",
  "检查绘图、浏览器、视频与加密环境是否就绪。": "Check whether drawing, browser, video and encryption environments are ready.",

  // ---------- 任务与步骤状态 ----------
  "排队中": "Queued",
  "AI 正在执行": "AI is working",
  "等待您确认": "Awaiting your confirmation",
  "全部完成 · 待确认成果": "All steps done · awaiting output confirmation",
  "执行失败": "Failed",
  "已被您否决": "Rejected by you",
  "已停止": "Stopped",
  "已确认（用户）": "Confirmed (user)",
  "已被否决": "Rejected",
  "未开始": "Not started",
  "已取消（未生效）": "Cancelled (not applied)",
  "已确认": "Confirmed",
  "AI 建议": "AI suggestion",
  "收起": "Collapse",
  "取消": "Cancel",
  "刷新": "Refresh",
  "删除": "Delete",
  "编辑": "Edit",
  "关闭": "Close",

  // ---------- 9 个流程步骤 ----------
  "解读任务书": "Read the brief",
  "读取任务书，提取用地、面积、退线、停车、功能与待确认问题。": "Read the brief and extract site, areas, setbacks, parking, program and open questions.",
  "推导设计策略": "Derive design strategy",
  "结合知识库形成愿景、定位、核心矛盾、策略支柱与空间框架。": "Combine the knowledge base into vision, positioning, core tensions, strategy pillars and spatial framework.",
  "主创讨论与方向": "Design workshop & directions",
  "模拟多专业角色开展多轮讨论，形成 2~3 个差异化设计方向。": "Simulate multi-disciplinary rounds of discussion to form 2–3 differentiated directions.",
  "方案体量、指标与比选": "Massing, metrics & comparison",
  "生成各方向体量，精确核算指标、12 项合规校核并加权比选。": "Generate massing per direction, compute metrics, run 12 compliance checks and weighted comparison.",
  "图纸与效果图": "Drawings & renderings",
  "自动绘制总平面、各层平面、立面、剖面、鸟瞰与关键空间效果图。": "Auto-draw site plan, floor plans, elevations, sections, aerial and key-space renderings.",
  "演示视频": "Presentation video",
  "为每个方案生成带字幕的 1080P 概念演示视频。": "Generate a subtitled 1080p concept video for each scheme.",
  "汇报文件": "Presentation package",
  "汇总 PPTX、离线 HTML 成果页与汇报素材。": "Assemble PPTX, offline HTML result page and presentation assets.",
  "无限画布成果": "Infinite canvas",
  "把全过程与成果铺到无限画布，供查看、拖拽与标注。": "Lay the whole process and outputs onto the infinite canvas for review, dragging and markup.",
  "交付完整性检查": "Delivery completeness check",
  "逐项核对全部交付物是否齐全，给出通过清单。": "Check every deliverable item by item and list what passed.",
};

const patterns = [
  [/^请求失败：(\d+)$/, "Request failed: $1"],
  [/^自检失败：([\s\S]+)$/, "Self-check failed: $1"],
  [/^(\d+) \/ (\d+) 步有成果$/, "$1 / $2 steps have output"],
  [/^项目目录：([\s\S]+)$/, "Project folder: $1"],
  [/^当前：([\s\S]+)$/, "Current: $1"],
  [/^模板：([\s\S]+)$/, "Template: $1"],
  [/^ · 模型 ([\s\S]+)$/, " · model $1"],
  [/^ · 含手动修改$/, " · manually edited"],
];

export default { exact, patterns };
