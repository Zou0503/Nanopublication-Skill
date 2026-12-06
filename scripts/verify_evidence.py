#!/usr/bin/env python3
"""Verify an assertion-extraction result against the extracted PDF pages.

Checks (fail => exit 1):
  * top-level fields: case_id, paper_title, status, assertions, uncertainties
  * status is one of the allowed values
  * every assertion has assertion_id / subject / relation / object /
    qualifiers(list) / provenance{source_paper, source_location{page,
    paragraph}, evidence_snippet, extraction_status in {direct, inferred}}
  * assertion_id values are unique
  * each direct-evidence snippet appears VERBATIM on the claimed PDF page;
    matching is whitespace-normalized and additionally tried against the
    layout-mode text (table rows) and a dehyphenated form (words broken
    across lines). If found only on another page, the correct page is
    reported so it can be fixed.

Usage:
    python3 verify_evidence.py <pages.json> <result.json>

Writes a human-readable report to stdout; exit 0 when everything passes.
"""
import json
import re
import sys

ALLOWED_STATUS = {"成功", "部分完成", "无法判断", "拒答",
                  "success", "partial", "undetermined", "refused"}
REQ_TOP = ["case_id", "paper_title", "status", "assertions", "uncertainties"]
REQ_ASSERTION = ["assertion_id", "subject", "relation", "object",
                 "qualifiers", "provenance"]
REQ_PROV = ["source_paper", "source_location", "evidence_snippet",
            "extraction_status"]


def norm(text):
    return re.sub(r"\s+", " ", text or "").strip()


def variants(page):
    """All normalized text forms a snippet may legitimately match."""
    out = []
    for key in ("text", "text_layout"):
        base = norm(page.get(key))
        if base:
            out.append((key, base))
            dehyph = base.replace("- ", "")  # words broken across lines
            if dehyph != base:
                out.append((key + "+dehyph", dehyph))
            compound = base.replace("- ", "-")  # compounds split at line end
            if compound != base:
                out.append((key + "+compound", compound))
    return out


def match_on_page(snippet, page):
    """Return the matching mode name, or None. The final fallback strips all
    hyphens on BOTH sides to tolerate extractors that drop the hyphen of a
    compound broken at a line end (e.g. LSA-distance -> LSAdistance)."""
    for mode, text in variants(page):
        if snippet in text:
            return mode
    bare = snippet.replace("-", "")
    if bare != snippet:
        for mode, text in variants(page):
            if bare in text.replace("-", ""):
                return mode + "+nohyph"
    return None


def load(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def main():
    if len(sys.argv) != 3:
        print("usage: verify_evidence.py <pages.json> <result.json>", file=sys.stderr)
        return 1
    pages_doc = load(sys.argv[1])
    result = load(sys.argv[2])
    pages = {p["page"]: p for p in pages_doc.get("pages", [])}

    errors, notes = [], []

    for field in REQ_TOP:
        if field not in result:
            errors.append(f"缺少顶层字段: {field}")
    if errors:
        print("\n".join(errors))
        return 1

    if result["status"] not in ALLOWED_STATUS:
        errors.append(f"status 非法: {result['status']!r}，允许值 {sorted(ALLOWED_STATUS)}")

    seen_ids = set()
    assertions = result.get("assertions") or []
    if not isinstance(assertions, list):
        errors.append("assertions 必须是数组")
        assertions = []

    for idx, a in enumerate(assertions):
        tag = a.get("assertion_id", f"<第{idx + 1}条>")
        for field in REQ_ASSERTION:
            if field not in a:
                errors.append(f"{tag}: 缺少字段 {field}")
        if not isinstance(a.get("qualifiers"), list):
            errors.append(f"{tag}: qualifiers 必须是数组")
        aid = a.get("assertion_id")
        if aid in seen_ids:
            errors.append(f"{tag}: assertion_id 重复")
        seen_ids.add(aid)

        prov = a.get("provenance") or {}
        for field in REQ_PROV:
            if field not in prov:
                errors.append(f"{tag}: provenance 缺少字段 {field}")
        status = prov.get("extraction_status")
        if status not in {"direct", "inferred"}:
            errors.append(f"{tag}: extraction_status 必须为 direct 或 inferred")

        loc = prov.get("source_location") or {}
        page = loc.get("page")
        snippet = norm(prov.get("evidence_snippet"))
        if snippet.startswith("[证据不足"):
            notes.append(f"{tag}: 标记为证据不足，跳过逐字校验")
            continue
        if not snippet:
            errors.append(f"{tag}: evidence_snippet 为空且未标注 [证据不足: 原因]")
            continue
        if page is None:
            errors.append(f"{tag}: source_location.page 缺失")
            continue
        try:
            page = int(page)
        except (TypeError, ValueError):
            errors.append(f"{tag}: source_location.page 不是整数: {page!r}")
            continue
        if page not in pages:
            errors.append(f"{tag}: 页码 {page} 超出 PDF 范围")
            continue

        hit_mode = match_on_page(snippet, pages[page])
        if hit_mode:
            if hit_mode != "text":
                notes.append(f"{tag}: 证据经 {hit_mode} 模式命中（表格版式/断行连字符所致，属正常）")
            continue
        elsewhere = [n for n, p in pages.items()
                     if n != page and match_on_page(snippet, p)]
        if elsewhere:
            errors.append(f"{tag}: 证据片段出现在第 {elsewhere} 页，而非声明的第 {page} 页")
        else:
            errors.append(f"{tag}: 证据片段未在 PDF 任何页逐字出现（检查是否为改写）")

    print(f"断言总数: {len(assertions)}")
    for n in notes:
        print("提示: " + n)
    if errors:
        print(f"\n校验失败，共 {len(errors)} 个问题:")
        for e in errors:
            print(" - " + e)
        return 1
    print("全部校验通过：字段齐全，证据片段均在声明页码逐字命中。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
