# nanopub-assertion-extraction 使用说明

对应赛题：阅读14｜Nanopublication（challenge id: product-arena-09-0e8befd4）
Skill 本体在 `skill/` 目录，入口为 `skill/SKILL.md`。最小调用示例见 `最小调用示例.md`。

## 1. 用途与适用条件

从科研论文 PDF 中拆解可独立判断真假的原子断言，为每条断言绑定逐字的最小证据片段与页码/段落定位，输出对齐 Nanopublication 四图结构（assertion / provenance / pubinfo）的机器可读 JSON，并用脚本回验证据。

适用：含文字层的论文 PDF，任务是「拆断言 + 绑证据 + 给来源」。
不适用：扫描件（无文字层）PDF（skill 会如实报「无法判断」）、非 PDF 输入（报「格式不支持」）、逐段全文翻译。

## 2. 运行依赖

| 依赖 | 版本 | 安装 | 用途 |
|-|-|-|-|
| Python 3 | ≥ 3.8 | 系统自带 | 三个脚本均为纯标准库实现，无第三方包依赖 |
| poppler-utils（pdftotext） | 任意近期版本 | `apt install poppler-utils` | 分页文字提取；缺失时脚本回退 pypdf（需 `pip install pypdf`），并警告表格证据可能无法逐字命中 |

脚本路径（相对 skill/ 目录）：`scripts/pdf_pages.py`、`scripts/verify_evidence.py`、`scripts/export_trig.py`。
资源约束：共 7 个 UTF-8 文本文件，合计约 31 KB，无符号链接，符合「≤50 文件、单文件 ≤500KB、总计 ≤2MB」。

## 3. 调用步骤（一次完整抽取与导出）

```bash
# 1) 分页提取文字（双模式：阅读顺序 + layout）
python3 scripts/pdf_pages.py 输入论文.pdf work/pages.json

# 2) 按 SKILL.md 工作流第 2–6 步：确认章节结构 → 圈定范围 →
#    断言拆解（规则见 references/extraction-rules.md）→ 证据绑定 →
#    按 references/output-schema.md 组装 result.json

# 3) 机器回验：字段齐全性 + 每条证据在声明页码逐字命中
python3 scripts/verify_evidence.py work/pages.json result.json

# 4) 可选：导出四图结构 TriG
python3 scripts/export_trig.py result.json assertions.trig --creator "你的名字"
```

评测（Harbor）环境下：输入为 `/input/case.json` 与 `task.md`，在 `/app/work` 工作，最终结果写 `/app/output/result.json`（含 case_id 及 output_contract 全部字段）。

## 4. 输入输出解释

- `pages.json`：每页含 `text`（阅读顺序，多栏句子连续）与 `text_layout`（表格行连续）双模式文本，另有 `text_layer` 标志与 `warnings`。
- `result.json`：顶层 `case_id` / `paper_title` / `status` / `assertions` / `uncertainties`；每条断言含 `assertion_id`、`subject`、`relation`、`object`、`qualifiers[]`、`provenance{source_paper, source_location{page, paragraph}, evidence_snippet, extraction_status}`。字段字典见 `skill/references/output-schema.md`。
- `assertions.trig`：对齐 Nanopublication Head/Assertion/Provenance/PubInfo 四图结构的轻量 TriG，供下游程序直接解析。

## 5. 异常与失败处理

- 非 PDF → `拒答`；无文字层 → `无法判断`（提示需 OCR）；找不到支撑证据的段落 → 跳过并记入 uncertainties，status 至多 `部分完成`。
- `verify_evidence.py` 任一 FAIL 必须修正后重跑；无法修正的断言删除或改标 `[证据不足: 原因]`。
- 脚本运行失败时保留已完成的部分结果落盘，status `部分完成` 并说明失败步骤。

## 6. 适用范围与限制

不做 OCR、不做全文翻译、不对图内像素做判读（只引用题注与正文文字）；跨页/跨段证据拆成多条断言分别绑定；TriG 导出为结构对齐的轻量格式，未做 Trusty URI 签名，正式发布需改用 nanopub-py。
