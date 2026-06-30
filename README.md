# PaperPilot — 电力电子文献管理 Skill 套件

基于 Claude Code 的电力电子论文快速筛选和精读笔记生成工具。直接在 VSCode 的 Claude Code 插件中运行，无需 GUI，无需额外 API。

## 功能

- **快速初筛**：对 Zotero 分类下的论文，自动生成中文摘要 + 关键配图，按细分方向精细分类
- **精细分类**：自动将论文归入电源变换器/功率器件/驱动电路/磁性元件等细分方向
- **深度链接**：笔记中每个结论都带 `zotero://` 链接，一键跳到 PDF 对应页面
- **断点续传**：中断后重跑自动跳过已完成的论文

## 前置条件

- [Claude Code](https://docs.anthropic.com/en/docs/claude-code)（VSCode 插件或 CLI）
- [Zotero](https://www.zotero.org/)（本地有论文库）
- Python 3.10+（需要 `pymupdf` 和 `pyyaml`）

## 快速开始

### 1. 安装依赖

```bash
pip install pymupdf pyyaml
```

### 2. 创建配置文件

```bash
cd V0.1
cp config.yaml.template config.yaml
```

编辑 `config.yaml`，填入你的路径：

- `zotero_data_dir`：Zotero 数据目录（在 Zotero 中：编辑 → 首选项 → 高级 → 数据存储位置）
- `zotero_db`：Zotero SQLite 路径（通常在数据目录下）
- `nutstore_dir`：坚果云同步目录（如果用坚果云同步附件，否则留空）
- `data_dir`：数据输出目录（所有生成的笔记存放位置）

在 `research_focus` 中配置你的研究方向关键词。

### 3. 运行

在 Claude Code 对话框中输入：

```
请按照 V0.1/skills/paper-quick-screen/SKILL.md 的流程，对 "GaN HEMT" 分类做快速初筛
```

**重要：告诉 Claude 你具体关注的方向**，这样筛选才有针对性。例如：

```
请按照 V0.1/skills/paper-quick-screen/SKILL.md 的流程，对 "Dynamic Gate Driver" 分类做快速初筛。
我关注的是 GaN HEMT 的有源驱动电路，特别是 dv/dt 控制和死区时间优化。
```

```
请按照 V0.1/skills/paper-quick-screen/SKILL.md 的流程，对 "AI" 分类做快速初筛。
我关注的是用机器学习优化 LLC 谐振变换器参数设计和磁性元件损耗预测。
```

### 4. 查看结果

筛选完成后，Claude 会告诉你结果在哪个目录。用 Obsidian 打开 `data_dir` 对应的文件夹：

- `00_汇总.md`：所有论文的分类汇总，按细分方向分组
- 各论文的 md 文件：详细笔记，包含中文摘要、关键配图、zotero:// 链接
- `.cache/` 目录：PDF 提取的原文和配图（笔记中的图片链接指向这里）

### 5. 筛选

在每篇论文的 md 文件中修改 Frontmatter 的 `status` 字段：

- `status: keep` — 值得精读
- `status: discard` — 跳过

## 目录结构

```
paperbasement/
├── README.md                    # 本文件
├── PLAN.md                      # 版本计划
├── .gitignore                   # 忽略 config.yaml 和 data/
├── V0.1/                        # 工具代码
│   ├── config.yaml.template     # 配置模板
│   ├── config.yaml              # 你的实际配置（不上传）
│   ├── scripts/
│   │   ├── zotero_query.py      # 查询 Zotero 数据库
│   │   ├── extract_pdf.py       # 提取 PDF 全文+配图
│   │   └── requirements.txt
│   ├── skills/
│   │   └── paper-quick-screen/
│   │       └── SKILL.md         # 快速初筛 Skill
│   └── templates/
│       └── 快速筛选模板.md
├── Reference/                   # 参考项目
└── data/                        # 数据输出（不上传）
    ├── notes/                   # 精读笔记（V0.3）
    ├── review/                  # 快速筛选结果
    │   └── 2026-06-30/
    │       ├── 00_汇总.md       # 汇总页面
    │       ├── 论文标题A.md      # 论文笔记
    │       ├── 论文标题B.md
    │       └── .cache/          # 过程文件（PDF文本、配图等）
    └── pdf_cache/               # PDF 临时缓存
```

## zotero:// 链接

笔记中包含两种可点击的链接：

- **在 Zotero 中打开**：`zotero://select/items/<KEY>` — 在 Zotero 库中选中该论文
- **打开 PDF**：`zotero://open-pdf/library/items/<KEY>` — 直接打开 PDF

如果链接不工作：

1. 确认 Zotero 客户端正在运行
2. 在 Zotero 中：编辑 → 设置 → 常规 → 勾选"允许此计算机上的其他应用程序与Zotero通讯"

## 支持的分类

工具不挑领域——你在 Zotero 里有什么分类就能筛什么。但精细分类功能针对电力电子方向优化：

| 大类         | 细分方向示例                           |
| ------------ | -------------------------------------- |
| 电源变换器   | LLC、DAB、CLLC、PFC、DC-DC、多电平     |
| 功率器件     | GaN HEMT、SiC MOSFET、E-mode/D-mode    |
| 驱动电路     | 有源驱动、隔离驱动、自举驱动、死区优化 |
| 磁性元件     | 平面变压器、矩阵变压器、磁集成         |
| 可靠性与建模 | 热建模、EMI、寄生参数提取、开关损耗    |

## 版本计划

| 版本 | 功能                | 状态    |
| ---- | ------------------- | ------- |
| V0.1 | 快速初筛            | ✅ 完成 |
| V0.2 | 自动下载 PDF        | 🔜      |
| V0.3 | 精读笔记            | 🔜      |
| V0.4 | 批量调度 + 断点续传 | 🔜      |
| V1.1 | 文献综述生成        | 🔜      |

## License

MIT