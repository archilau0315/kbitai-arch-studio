# 知识库维护说明

知识库存放规范标准、设计原理、类型策略、案例参考、材料构造、气候地域、表达汇报与经验复盘。它既是灵感库，更是设计输出与合规校核的依据：策略阶段按项目类型与场地条件检索，引用条目会出现在策略报告、PPT、HTML 与画布中。

## 存放位置

- 主文件：技能目录下 `knowledge/kb.json`
- 可读导出：`arch.py kb export --out knowledge/kb.md`
- 自定义项目专用知识库：所有 `kb` 命令加 `--kb <路径>`；`strategy --kb <路径>`

## 条目字段

| 字段 | 说明 |
| --- | --- |
| `id` | 自动生成，前缀按类别：REG 规范、PRI 原理、TYP 类型、CAS 案例、MAT 材料、CLI 气候、PRE 表达、LES 复盘 |
| `category` | regulation / principle / typology / case / material / climate / precedent / lesson |
| `subcategory` | 自定子类，如“防火与疏散”“院落原型” |
| `title` / `summary` | 标题与一句话摘要（必须填写） |
| `content` | 要点列表（字符串数组），每条 1~3 句，便于引用与展示 |
| `tags` | 关键词，用于检索加权 |
| `project_types` | 适用项目类型：文化创意 / 办公 / 商业 / 居住 / 教育 / 通用 |
| `applicability` | 适用阶段或条件说明 |
| `source` / `source_type` | 来源与可信度类型（国家标准、地方规定、案例、经验等） |
| `status` | verified（已核实）/ reference（参考）/ draft（草稿） |
| `confidence` | high / medium / low |
| `version` / `created_at` / `updated_at` | 自动维护；每次 update 版本号 +1 |

## 增删改查命令

```bash
# 查看统计与分类
python scripts/arch.py kb stats
python scripts/arch.py kb list --category regulation --limit 50

# 检索（支持中文二字切片，多词空格分隔）
python scripts/arch.py kb search "滨水 院落 文化" --project-type 文化创意 --limit 10
python scripts/arch.py kb show REG-001

# 新增（content 可多次传入，tags / project-types 用逗号分隔）
python scripts/arch.py kb add --category principle --title "立体街巷" --summary "用连续公共路径组织分散体量" \
  --content "路径宽度 6~12m，避免尽端" --content "每 60~80m 设置放大节点" \
  --tags "街巷,公共空间,分期" --project-types "文化创意,商业" --status verified

# 修改：只传需要改的字段，未传字段保持不变
python scripts/arch.py kb update PRI-008 --summary "新摘要" --content "新要点一" --content "新要点二"

# 删除：必须加 --yes 确认
python scripts/arch.py kb delete PRI-008 --yes

# 导出 Markdown 供团队阅读 / 归档
python scripts/arch.py kb export --out knowledge/kb.md
```

## 检索与引用机制

1. **检索打分**：标题、摘要、标签、内容、子类分别加权；中文按二字切片匹配，查询词按空格拆分累计得分；支持按类别与项目类型过滤。
2. **项目检索**：策略阶段调用 `retrieve_for_project(kb, analysis, limit=14)`，按项目类型、设计目标、场地关键词（滨水、院落、旧工业、社区等）加权，并保证规范、原理、类型、案例、材料等类别都有代表条目。
3. **可追溯**：`strategy/selected_knowledge.json` 与 `strategy.json` 的 `knowledge_used` 保存本次引用条目；PPT/HTML 知识页与策略引用均可回溯到 ID。
4. **修改后重跑**：更新规范或设计要点后，只需重跑 `strategy → workshop → design → draw → film → present → canvas`，所有输出会同步更新引用与说法（体量参数若未变，图纸无需重画）。

## 维护约定

- 规范类条目必须写清“条文要点 + 适用条件 + 来源”，概念阶段只做校核提示，不替代报建审查。
- 案例优先记录“可迁移的空间手法”，不要只写项目简介。
- 删除条目前确认没有正在运行的项目依赖该 ID；如仅需停用，可先把 `status` 改为 `draft`。
- 建议每季度复核一次规范条目，地方标准以项目所在地最新文件为准。
- 种子数据 46 条仅作起步，真正体现团队经验的是后续持续积累的项目复盘（category=lesson）。
