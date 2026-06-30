---
name: paper-quick-screen
description: 对 Zotero 指定分类下的电力电子论文进行 AI 快速初筛，按细分方向精细分类，生成中文摘要+关键配图。
---

# Paper Quick Screen — 电力电子论文快速初筛

## 0. 首次运行检查

**在执行任何操作之前，先检查配置文件是否存在。**

如果 `V0.1/config.yaml` 不存在：
1. 告诉用户需要先创建配置文件
2. 读取 `V0.1/config.yaml.template` 作为模板
3. 请用户提供以下信息：
   - Zotero 数据目录路径（在 Zotero 中：编辑 → 首选项 → 高级 → 文件和文件夹）
   - 坚果云同步目录路径（如果用坚果云同步附件，否则留空）
   - 数据输出目录路径（所有笔记、筛选结果存放的位置）
   - 他具体关注的研究方向（如：D-mode GaN 负压直接驱动方案、LLC 谐振变换器宽增益设计）
4. 根据用户输入生成 `V0.1/config.yaml`

## 1. 接收用户输入

用户输入示例：
```
/paper-quick-screen D-mode GaN
```

或更具体的：
```
/paper-quick-screen D-mode GaN
我关注的是 D-mode GaN 负压直接驱动方案
```

**用户可以附带说明他具体关注的细分方向**，这非常重要——它决定了：
- 相关性评分的基准（哪些论文算"高度相关"）
- 精细分类的粒度（按用户关注的方向细分）
- 汇总页面的排序（高相关的排前面）

**第一步：列出可用分类**

运行：
```bash
python V0.1/scripts/zotero_query.py --config V0.1/config.yaml --list-collections
```

如果用户没有指定分类，列出所有分类供选择。

## 2. 查询论文列表

```bash
python V0.1/scripts/zotero_query.py \
  --config V0.1/config.yaml \
  --collection "<分类名称>" \
  --output <data_dir>/review/<YYYY-MM-DD>/.cache/paper_list.json
```

**⚠️ 注意**：过程文件（paper_list.json、extraction_result.json 等）放在 `.cache/` 子目录下，不要放在 review 根目录。review 目录只放汇总页面和各论文的 md 笔记。

解析输出，将论文分为有 PDF 和无 PDF 两组。

## 3. 提取 PDF 内容

```bash
python V0.1/scripts/extract_pdf.py \
  --config V0.1/config.yaml \
  --keys "<key1>,<key2>,..." \
  --output <data_dir>/review/<YYYY-MM-DD>/.cache/
```

提取结果（text.txt、figures/）也放在 `.cache/` 目录中。

**⚠️ key 区分**：
- `itemKey`：论文的 Zotero key（如 `JJNFECFJ`），用于 `zotero://` 链接和文件命名
- `attachment_key`：PDF 附件的 key（如 `L3ACR242`），仅用于在 storage/zip 中定位文件
- **所有 zotero:// 链接和文件名必须使用 itemKey**

## 4. 逐篇生成快速筛选笔记

### 4.1 阅读全文并提取 Figure 信息

仔细阅读 `text.txt`，重点关注：
- 摘要和结论
- 方法部分（拓扑、器件、控制策略）
- 实验结果（效率、频率、功率等关键数据）
- **Figure 标题**：从正文中提取每个 Figure 的编号和完整标题（英文原文）

**Figure 标题提取规则**：
- 论文中的 Figure 标题通常在图下方，格式如 "Fig. 2. Direct drive using charge pump for a cascode device."
- 抄录原文标题，不要自己翻译或概括——因为用户需要根据标题在论文中定位原图
- 如果标题跨行，合并为一行

### 4.2 精细分类

根据论文内容和用户描述的研究方向，对论文进行**多维度精细分类**：

**维度 1：所属大类**
- 电源变换器（power_converter）
- 功率器件（power_device）
- 驱动电路（gate_driver）
- 磁性元件（magnetics）
- 可靠性与建模（reliability）
- 其他（other）

**维度 2：细分方向**
- 电源变换器 → 拓扑（LLC/DAB/CLLC/飞跨电容...）、应用（DC-DC/PFC/EV充电...）、控制策略
- 功率器件 → 材料（GaN/SiC）、器件类型（HEMT/MOSFET/IGBT）、封装
- 驱动电路 → 拓扑（隔离/自举/有源驱动）、功能（死区优化/dv/dt控制）
- 磁性元件 → 元件类型（平面变压器/矩阵变压器）、分析（铁损/铜损/磁集成）

**维度 3：与用户研究方向的相关性**
- ⭐⭐⭐⭐⭐：直接命中用户描述的具体方向
- ⭐⭐⭐⭐：高度相关，方向相近
- ⭐⭐⭐：同领域不同方向
- ⭐⭐：电力电子但方向较远
- ⭐：基本无关

### 4.3 生成笔记内容

按 `templates/快速筛选模板.md` 格式生成，**严格遵守以下规则**：

**语言**：全部中文。

**摘要**：必须包含研究问题、方法、结论。用**加粗**标注关键信息（器件型号、拓扑名称、关键数据）。

**核心方法**：必须具体到拓扑/器件/方法，用**加粗**标注核心技术点。
- ✅ "采用**半桥 LLC 谐振拓扑**，**GaN HEMT EPC2034**器件，**变频控制**策略，PLECS 仿真验证"
- ❌ "本文研究了一种新型变换器"

**关键结果**：必须包含具体数字，用**加粗**标注关键数据。
- ✅ "在 **1MHz** 开关频率下实现 **98.2%** 峰值效率，功率密度达 **150W/in³**"
- ❌ "实验结果表明该方法具有优越性"

**关键配图**：
- 选择 **3-4 张**最有信息量的图
- 优先级：拓扑图 > 效率曲线 > 关键波形 > 损耗分析 > 实验平台
- **图片文件名必须与论文中的 Figure 编号一致**：
  - 提取脚本输出的文件名格式为 `fig{N}_p{page}.png`（N = 论文中的 Figure 编号）
  - 在 markdown 中引用时写 `![Fig. N](.cache/<itemKey>/figures/fig{N}_p{page}.png)`
- **图片标题直接抄录论文中的原文 Figure 标题**，不要自己概括
  - ✅ `> Fig. 2. Direct drive using charge pump for a cascode device.`
  - ❌ `> 图2：电荷泵直接驱动电路拓扑`（自己概括的，可能不准确）
- 这样用户可以根据标题在论文中精确定位原图

### 4.4 写入文件

- **文件名**：使用论文标题的简短中文翻译（≤50字符，去掉特殊字符）
- **路径**：`<data_dir>/review/<YYYY-MM-DD>/<文件名>.md`
- 配图在 `.cache/<itemKey>/figures/` 目录下

## 5. 生成汇总页面

所有论文处理完后，生成 `<data_dir>/review/<YYYY-MM-DD>/00_汇总.md`：

```markdown
# 快速筛选汇总 — <分类名称> — <日期>

共 X 篇论文，其中 Y 篇有 PDF。

用户关注方向：<用户描述的具体方向>

## 按细分方向分类

### 驱动电路 — D-mode GaN 负压直接驱动（3篇）

| 状态 | 相关性 | 标题 | 来源 | 年份 | 操作 |
| --- | --- | --- | --- | --- | --- |
| pending | ⭐⭐⭐⭐⭐ | [论文标题](文件名.md) | ISPSD 2015 | 2015 | [PDF](zotero://open-pdf/library/items/ITEMKEY) |

### 电源变换器 — 图腾柱 PFC（2篇）

| ... | ... | ... | ... | ... | ... |

## 建议精读（⭐⭐⭐⭐⭐ 和 ⭐⭐⭐⭐）

1. **论文标题** — 为什么值得精读（一句话，说明与用户研究方向的具体关联）
2. ...

## 无 PDF 论文

| 标题 | DOI |
| --- | --- |
| ... | ... |

## 操作说明

1. 在 Obsidian 中打开本汇总页面
2. 点击论文标题链接查看详细笔记
3. 在每篇论文的 md 文件中修改 `status: pending` → `status: keep` 或 `status: discard`
4. 配图在 `.cache/` 目录中，笔记中的图片链接已指向正确位置
```

**⚠️ 关键规则**：
- 汇总页面中所有论文必须用**标题**展示，不能用 itemKey
- 按**细分方向**分组展示，不要把所有论文堆在一个表格里
- 相关性最高的排在最前面

## 6. zotero:// 链接说明

生成的笔记中包含两种 zotero:// 链接：
- `zotero://select/items/<itemKey>` — 在 Zotero 中选中该论文
- `zotero://open-pdf/library/items/<itemKey>` — 打开该论文的 PDF

**如果链接点击后没有反应**：
1. 确认 Zotero 客户端正在运行
2. 在 Zotero 中：编辑 → 首选项 → 常规 → 勾选"允许 Zotero 处理 zotero:// 链接"
3. 如果仍然不行，可以手动在 Zotero 中搜索论文标题打开

## 7. 关键约束

- **语言**：笔记全部中文
- **准确性**：忠实原文，不编造数据或结论
- **配图**：从 PDF 提取真实图片，Figure 编号与论文一致
- **图片标题**：直接抄录论文原文，不自己概括
- **不翻译公式**：公式保持 LaTeX 原样
- **不编造关联**：无关论文如实评分
- **区分 key**：zotero:// 用 itemKey，文件定位用 attachment_key
- **标题可读**：面向用户展示用论文标题，不用 itemKey
- **过程文件隔离**：paper_list.json、extraction_result.json、text.txt、figures/ 都放在 `.cache/` 目录
