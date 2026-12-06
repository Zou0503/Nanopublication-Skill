#!/usr/bin/env python3
"""Extract per-page text from a PDF and detect missing text layer.

Usage:
    python3 pdf_pages.py <input.pdf> <pages.json>

Output JSON:
    {
      "pdf_path": str,
      "page_count": int,
      "text_layer": true|false,        # false when extracted text is (near) empty
      "pages": [{"page": 1, "text": "...", "text_layout": "..."}, ...],
      "warnings": [str]
    }

Each page carries two extraction modes because neither alone preserves
verbatim evidence in all layouts:
  * "text"        — pdftotext default (reading order): keeps multi-column
                    prose sentences contiguous;
  * "text_layout" — pdftotext -layout: keeps table rows and column-aligned
                    material contiguous (prose in multi-column pages may be
                    interleaved).
verify_evidence.py matches snippets against both.

Exit codes: 0 success (check text_layer flag); 1 unreadable / non-PDF input;
2 no extraction backend available. Falls back to pypdf (default mode only)
when pdftotext is unavailable.
"""
import json
import shutil
import subprocess
import sys

MIN_CHARS_PER_PAGE = 20  # below this average a page is treated as having no text


def run_pdftotext(pdf_path, layout):
    cmd = ["pdftotext"] + (["-layout"] if layout else []) + [pdf_path, "-"]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or "pdftotext failed")
    pages = proc.stdout.split("\f")
    # trailing form feed produces a final empty chunk
    if pages and not pages[-1].strip():
        pages = pages[:-1]
    return pages


def extract_with_pypdf(pdf_path):
    from pypdf import PdfReader  # type: ignore
    reader = PdfReader(pdf_path)
    return [(page.extract_text() or "") for page in reader.pages]


def main():
    if len(sys.argv) != 3:
        print("usage: pdf_pages.py <input.pdf> <pages.json>", file=sys.stderr)
        return 1
    pdf_path, out_path = sys.argv[1], sys.argv[2]
    if not pdf_path.lower().endswith(".pdf"):
        print("格式不支持: 输入不是 PDF 文件", file=sys.stderr)
        return 1

    warnings = []
    try:
        if shutil.which("pdftotext"):
            default_pages = run_pdftotext(pdf_path, layout=False)
            layout_pages = run_pdftotext(pdf_path, layout=True)
            if len(layout_pages) != len(default_pages):
                warnings.append("两种提取模式页数不一致，layout 文本可能错位")
                n = min(len(layout_pages), len(default_pages))
                layout_pages = (layout_pages + [""] * len(default_pages))[:n] \
                    if n == len(default_pages) else layout_pages + [""] * (len(default_pages) - n)
        else:
            try:
                default_pages = extract_with_pypdf(pdf_path)
                layout_pages = [""] * len(default_pages)
                warnings.append("pdftotext 不可用，已使用 pypdf 回退提取（仅阅读顺序模式，表格证据可能无法逐字命中）")
            except ImportError:
                print("无可用 PDF 提取后端（pdftotext / pypdf 均缺失）", file=sys.stderr)
                return 2
    except Exception as exc:  # unreadable / encrypted / corrupt
        print(f"PDF 读取失败: {exc}", file=sys.stderr)
        return 1

    pages = [
        {"page": i + 1,
         "text": t,
         "text_layout": layout_pages[i] if i < len(layout_pages) else ""}
        for i, t in enumerate(default_pages)
    ]
    nonempty = [p for p in pages if len(p["text"].strip()) >= MIN_CHARS_PER_PAGE]
    text_layer = bool(pages) and len(nonempty) >= max(1, len(pages) // 2)
    if not text_layer:
        warnings.append("检测到无文字层 PDF，无法提取断言（可能为扫描件，需要 OCR）")

    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(
            {
                "pdf_path": pdf_path,
                "page_count": len(pages),
                "text_layer": text_layer,
                "pages": pages,
                "warnings": warnings,
            },
            fh, ensure_ascii=False, indent=2,
        )
    print(f"pages={len(pages)} text_layer={text_layer} -> {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
