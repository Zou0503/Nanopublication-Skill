#!/usr/bin/env python3
"""Export an assertion-extraction result JSON to a nanopublication-style
four-graph TriG document (Head / Assertion / Provenance / Publication Info).

This is a lightweight structural export aligned with the nanopublication
model (https://nanopub.net/docs/guidelines/): each extracted assertion gets
its own assertion named graph, the provenance graph links every assertion
graph to its source paper, page/paragraph location and verbatim evidence
snippet, and the publication-info graph records creator and time. It is NOT
a cryptographically signed (Trusty URI) nanopublication; publish via
nanopub-py if a formal nanopublication is needed.

Usage:
    python3 export_trig.py <result.json> <output.trig> [--creator NAME]

Exit 0 on success, 1 on invalid input.
"""
import datetime
import hashlib
import json
import re
import sys


def esc(text):
    """Escape a Python string for a Turtle/TriG literal."""
    return (text or "").replace("\\", "\\\\").replace('"', '\\"') \
                      .replace("\n", "\\n").replace("\r", "")


def slug(text):
    text = re.sub(r"[^A-Za-z0-9]+", "-", text or "item").strip("-").lower()
    return text[:40] or "item"


def main(argv):
    if len(argv) < 3:
        print("usage: export_trig.py <result.json> <output.trig> [--creator NAME]",
              file=sys.stderr)
        return 1
    result_path, out_path = argv[1], argv[2]
    creator = "nanopub-assertion-extraction skill"
    if "--creator" in argv:
        i = argv.index("--creator")
        if i + 1 >= len(argv):
            print("--creator 需要一个参数", file=sys.stderr)
            return 1
        creator = argv[i + 1]

    with open(result_path, encoding="utf-8") as fh:
        result = json.load(fh)
    assertions = result.get("assertions") or []
    if not assertions:
        print("result.json 中没有断言，无法导出", file=sys.stderr)
        return 1

    seed = f"{result.get('case_id','')}|{result.get('paper_title','')}"
    node = "np" + hashlib.sha256(seed.encode("utf-8")).hexdigest()[:12]
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()

    lines = [
        "@prefix :      <http://example.org/assertion-export/> .",
        "@prefix this:  <http://example.org/assertion-export/%s> ." % node,
        "@prefix np:    <http://www.nanopub.org/nschema#> .",
        "@prefix prov:  <http://www.w3.org/ns/prov#> .",
        "@prefix dct:   <http://purl.org/dc/terms/> .",
        "@prefix xsd:   <http://www.w3.org/2001/XMLSchema#> .",
        "",
        "# ---- Head ----",
        "this:Head {",
        "  this: a np:Nanopublication ;",
    ]
    for a in assertions:
        lines.append("    np:hasAssertion this:%s ;" % a["assertion_id"])
    lines += [
        "    np:hasProvenance this:Provenance ;",
        "    np:hasPublicationInfo this:PubInfo .",
        "}",
        "",
        "# ---- Assertion graphs (one per assertion) ----",
    ]
    for a in assertions:
        aid = a["assertion_id"]
        lines.append("this:%s {" % aid)
        lines.append('  this:sub-%s this:rel-%s this:obj-%s .'
                     % (slug(a.get("subject")), slug(a.get("relation")),
                        slug(a.get("object"))))
        lines.append('  this:sub-%s dct:title "%s" .'
                     % (slug(a.get("subject")), esc(a.get("subject"))))
        lines.append('  this:rel-%s dct:title "%s" .'
                     % (slug(a.get("relation")), esc(a.get("relation"))))
        lines.append('  this:obj-%s dct:title "%s" .'
                     % (slug(a.get("object")), esc(a.get("object"))))
        for q in a.get("qualifiers") or []:
            lines.append('  this:%s dct:description "qualifier: %s" .'
                         % (aid, esc(q)))
        lines.append("}")
        lines.append("")

    lines += ["# ---- Provenance ----", "this:Provenance {"]
    for a in assertions:
        prov = a.get("provenance") or {}
        loc = prov.get("source_location") or {}
        aid = a["assertion_id"]
        lines.append('  this:%s prov:wasDerivedFrom "%s" ;'
                     % (aid, esc(prov.get("source_paper"))))
        lines.append('    dct:bibliographicCitation "page %s, %s" ;'
                     % (esc(str(loc.get("page", ""))),
                        esc(str(loc.get("paragraph", "")))))
        lines.append('    dct:description "evidence: %s" ;'
                     % esc(prov.get("evidence_snippet", "")))
        lines.append('    dct:type "%s" .' % esc(prov.get("extraction_status", "")))
    lines += [
        "}",
        "",
        "# ---- Publication Info ----",
        "this:PubInfo {",
        '  this: dct:creator "%s" ;' % esc(creator),
        '    dct:created "%s"^^xsd:dateTime ;' % now,
        '    dct:source "%s" ;' % esc(result.get("paper_title", "")),
        '    dct:description "Lightweight export; sign and publish with '
        'nanopub-py for a formal nanopublication." .',
        "}",
        "",
    ]

    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))
    print(f"exported {len(assertions)} assertion graphs -> {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
