# 输出 JSON 字段字典（result.json）

每个案例输出一份 JSON，写入评测约定的 `result.json`。字段缺失即视为不完整结果。

## 顶层字段

| 字段 | 类型 | 说明 |
|-|-|-|
| `case_id` | string | 来自输入 case.json 的案例标识，原样回传 |
| `paper_title` | string | 论文标题，从 PDF 首页或 metadata 提取；提取不到填 null 并在 uncertainties 说明 |
| `status` | string | `成功` / `部分完成` / `无法判断` / `拒答` |
| `assertions` | array | 断言对象数组，见下表；无可提取断言时为 `[]` |
| `uncertainties` | array of string | 未报告项、无法判断项、材料冲突、跳过段落及原因 |
| `source_files` | array of string | 实际读取的输入文件路径（便于复核） |

若平台 task.md / case.json 的 output_contract 约定了额外字段，全部原样保留并填充。

## 断言对象字段

| 字段 | 类型 | 说明 |
|-|-|-|
| `assertion_id` | string | 自动生成，格式 `A001`、`A002`…，在结果内唯一 |
| `subject` | string | 主体，用原文术语 |
| `relation` | string | 关系，优先受控词表（见 extraction-rules.md §3），否则原文动词短语 |
| `object` | string | 客体，用原文术语；纯属性陈述可填属性短语 |
| `qualifiers` | array of string | 限定条件（实验条件、适用范围、强度、模态），无则 `[]` |
| `provenance` | object | 来源元数据，见下表 |
| `uncertainty_note` | string, 可选 | inferred 断言的推论依据，或该断言特有的疑点 |

## provenance 字段

| 字段 | 类型 | 说明 |
|-|-|-|
| `source_paper` | string | 论文标题（首页或 metadata） |
| `source_location` | object | `{"page": int, "paragraph": string}`；图表证据时 paragraph 填 `Fig. 2 caption` / `Table 1` 等 |
| `evidence_snippet` | string | 最小充分证据片段，**逐字**摘自原文；无精确支撑时填 `[证据不足: 原因]` |
| `extraction_status` | string | `direct`（直接证据）或 `inferred`（间接推论，须配 uncertainty_note） |

## 状态判定

- `成功`：所有生成的断言均通过证据校验，无遗留未决问题。
- `部分完成`：部分断言证据不足被标记、部分段落无法定位、或个别字段缺失。
- `无法判断`：无文字层 PDF、材料与任务不匹配等导致无法产出有效断言。
- `拒答`：输入格式不支持（非 PDF）等，附原因。

## 示例输出（**完全虚构，非来自任何真实论文**，仅说明字段形态）

```json
{
  "case_id": "demo-000",
  "paper_title": "虚构示例：某不存在论文的标题",
  "status": "部分完成",
  "assertions": [
    {
      "assertion_id": "A001",
      "subject": "化合物 X-217",
      "relation": "inhibits",
      "object": "激酶 K9",
      "qualifiers": ["体外实验", "IC50 约 3 nM"],
      "provenance": {
        "source_paper": "虚构示例：某不存在论文的标题",
        "source_location": {"page": 4, "paragraph": "§3.2, para.1"},
        "evidence_snippet": "X-217 potently inhibited K9 in vitro (IC50 ≈ 3 nM)",
        "extraction_status": "direct"
      }
    },
    {
      "assertion_id": "A002",
      "subject": "化合物 X-217",
      "relation": "has_property",
      "object": "临床潜力",
      "qualifiers": [],
      "uncertainty_note": "由 A001 的体外活性数据推得，原文未直接陈述",
      "provenance": {
        "source_paper": "虚构示例：某不存在论文的标题",
        "source_location": {"page": 4, "paragraph": "§3.2, para.1"},
        "evidence_snippet": "X-217 potently inhibited K9 in vitro (IC50 ≈ 3 nM)",
        "extraction_status": "inferred"
      }
    }
  ],
  "uncertainties": ["§4 讨论第 2 段涉及未发表的补充数据，原文未给出数值，已跳过"],
  "source_files": ["/app/work/input.pdf"]
}
```
