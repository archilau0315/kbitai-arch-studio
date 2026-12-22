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
