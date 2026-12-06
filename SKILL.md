---
name: nanopub-assertion-extraction
description: 从科研论文 PDF 中拆解可独立判断真假的原子断言，为每条断言绑定逐字的最小证据片段与页码/段落定位，附 provenance 来源元数据，输出对齐 Nanopublication 四图结构（assertion / provenance / pubinfo）的机器可读 JSON，并用脚本回验证据。适用于「把这段结论拆成可验证的断言并给出原文依据」「抽取论文断言+证据+来源定位成结构化 JSON」「按 Nanopublication 方式做断言拆解与证据绑定」等任务。不用于逐段全文翻译（用 literature-translation）或固定字段论文卡片（用 paper-card-notes），也不处理扫描件 OCR 本身。
---

# Nanopub 断言拆解与证据绑定

把论文段落拆成一条条可独立判断真假的科研断言（单一主-谓-宾），每条绑定逐字的最小充分证据片段和页码/段落定位，输出可机器解析、可用脚本复核的 JSON。四个目标：拆得细、对得上、追得回、读得懂。

## 适用条件与输入识别

1. 先读任务说明确定解析范围：题目/用户指定的段落、章节或问题边界；未指定时聚焦论文的关键结论段落（结果、讨论），不试图覆盖全文。
2. 输入必须是含文字层的 PDF。依次判定：
   - 非 PDF 输入 → status `拒答`，输出「格式不支持」，结束。
   - PDF 无文字层（`pdf_pages.py` 报告 `text_layer: false`）→ status `无法判断`，输出「检测到无文字层 PDF，无法提取断言」，结束；不凭文件名或领域标签补造内容。
3. 论文标题取自 PDF 首页或 metadata，提取不到填 null 并记入 uncertainties。

## 工作流程

1. **分页提取文字**：`python3 scripts/pdf_pages.py <input.pdf> work/pages.json`。检查返回的 `text_layer` 与 `warnings`。每页同时保存阅读顺序文本（多栏正文句子连续）与 layout 文本（表格行连续），证据片段可取自任一模式，校验脚本两种都试。
2. **确认论文自身结构**：从 pages.json 的页首/标题行识别章节编号与标题，建立「§编号 → 页码」映射，用于段落定位。
3. **圈定解析范围**：按任务说明选出目标段落；用章节号 + 段序（§x.y, para.n）给每段编号，图表题注单独编号（Fig. n caption / Table n）。
4. **断言拆解**：逐段拆出原子断言，规则全文见 [references/extraction-rules.md](references/extraction-rules.md)：
   - 一条断言只含一个主体-关系-客体；并列、因果、条件、对比句必须拆分。
   - 限定条件（实验条件、适用范围、强度、模态、否定）完整保留进 `qualifiers`，不得剥离。
   - relation 优先映射受控词表，映射不到用原文动词短语并记入 uncertainties。
5. **证据绑定**：每条断言绑定原文中直接支撑它的最短连续文本（逐字，不改写、不拼接），记录页码 + 段落标识；图表证据记图表编号。区分 `direct` 与 `inferred`（inferred 必须写推论依据）。找不到精确支撑时 evidence_snippet 填 `[证据不足: 原因]`，并记入顶层 uncertainties。
6. **组装结果**：按 [references/output-schema.md](references/output-schema.md) 的字段字典填充，骨架可复制 [assets/output_template.json](assets/output_template.json)。顶层必含 `case_id`、`paper_title`、`status`、`assertions`、`uncertainties`。
7. **脚本回验**：`python3 scripts/verify_evidence.py work/pages.json <result.json>`。任何 FAIL 必须修正后重跑，直至通过；无法修正的断言删除或改标 `[证据不足: 原因]`。
8. **可选导出**：`python3 scripts/export_trig.py <result.json> <out.trig> --creator <名称>` 生成对齐 Nanopublication Head/Assertion/Provenance/PubInfo 四图结构的 TriG，供下游程序直接解析；需要正式签名发布时改用 nanopub-py。

## 异常处理

| 情况 | 处置 |
|-|-|
| 输入非 PDF | status `拒答`，说明「格式不支持」 |
| 无文字层 PDF | status `无法判断`，说明需 OCR，不做内容猜测 |
| 段落找不到支撑证据 | 跳过该段，段落标识与原因记入 uncertainties，status 至多 `部分完成` |
| 证据与断言冲突（原文反证） | 不输出该断言，冲突内容记入 uncertainties |
| 标题/作者/年份等元数据提取失败 | 字段填 null，记入 uncertainties |
| 提取或校验脚本运行失败 | 保留已完成的部分结果，status `部分完成`，说明失败步骤与可人工接管位置 |

## 质量红线

一条断言多个关系、限定条件被剥离、否定极性被反转、证据片段非逐字、页码凭空填写、把「无法判断」写成事实——任一出现即返工，详见 references/extraction-rules.md §5。

## 评测运行契约（Harbor / DeepSeek Harness 环境）

- 输入：`/input/case.json` 与 `task.md`；PDF 原文按题目给定的实际路径读取，不依据标签臆测内容。
- 工作目录 `/app/work`；最终结果写入 `/app/output/result.json`，含 `case_id` 及 output_contract 要求的全部字段，如实填写 status、sources 与 uncertainties。
- 预算受限（请求数与时间均有限）：先产出一份通过校验的最小可用 result.json 落盘，再逐步扩充断言覆盖。
- 示意输出与示例不得冒充正式案例结果；不得在结果中写入预制答案。

## 限制

- 不做扫描件 OCR；不做全文翻译；不覆盖非文本证据（图内曲线读数等只引用题注文字）。
- 跨页、跨段落的复合证据拆成多条断言分别绑定，不拼接 snippet。
- TriG 导出是结构对齐的轻量格式，未做 Trusty URI 签名，不是正式发布的 nanopublication。
