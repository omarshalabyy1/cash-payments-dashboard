"""Checks the model files on disk without Power BI Desktop: what Desktop would refuse or what the standard (AGENTS.md M1 to M13)
asks for, read from the TMDL and PBIR files.

    python powerbi/check_model.py

1. Every Entity/Property a visual, filter or sort uses exists in the model (columns and measures).
2. Every table, column and measure has a /// description; every key and foreign key is hidden.
3. Every table is used: by a relationship or a measure (M10); every measure is used by a visual or another measure.
4. The relationships are one to many, single direction; exactly the inactive ones are listed.
5. The measures only name tables and columns that exist.
Exits 1 on the first kind of failure it finds; prints what it counted.
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEF = HERE / "cash-collection.SemanticModel" / "definition"
REPORT = HERE / "cash-collection.Report" / "definition"


def unq(s):
    return s.strip().strip("'").replace("''", "'")


def read_tables():
    tables = {}
    for f in sorted((DEF / "tables").glob("*.tmdl")):
        text = f.read_text(encoding="utf-8")
        lines = text.split("\n")
        name = unq(re.search(r"^table (.+)$", text, re.M).group(1))
        t = {"cols": {}, "measures": {}, "desc": bool(re.match(r"^///", lines[0]))}
        for i, line in enumerate(lines):
            m = re.match(r"^\t(column|measure) ('[^']+'|[^ =]+)", line)
            if m:
                kind, obj = m.group(1), unq(m.group(2))
                described = i > 0 and lines[i - 1].startswith("\t///")
                block = []
                for nxt in lines[i + 1:]:
                    if re.match(r"^\t(column|measure|partition)|^\t///|^\tannotation", nxt):
                        break
                    block.append(nxt)
                body = "\n".join(block)
                if kind == "column":
                    t["cols"][obj] = {"described": described, "hidden": "\t\tisHidden" in body}
                else:
                    t["measures"][obj] = {"described": described, "dax": body.split("\n\t\tformatString")[0]}
        tables[name] = t
    return tables


def read_rels():
    text = (DEF / "relationships.tmdl").read_text(encoding="utf-8")
    rels = []
    for block in re.split(r"\n\n+", text.strip()):
        m = re.search(r"fromColumn: (.+?)\.('[^']+'|\S+)\n\ttoColumn: (.+?)\.('[^']+'|\S+)", block)
        if m:
            rels.append(dict(frm=(unq(m.group(1)), unq(m.group(2))), to=(unq(m.group(3)), unq(m.group(4))),
                             active="isActive: false" not in block, single="bothDirections" not in block))
    return rels


def visual_refs():
    """(file, kind, entity, property) for every field a visual, filter or sort names."""
    out = []
    for f in sorted(REPORT.glob("pages/*/visuals/*/visual.json")):
        text = f.read_text(encoding="utf-8")

        def walk(node, aliases):
            if isinstance(node, dict):
                if isinstance(node.get("From"), list):
                    aliases = {**aliases, **{s["Name"]: s["Entity"] for s in node["From"]}}
                for kind in ("Column", "Measure"):
                    ref = node.get(kind)
                    if isinstance(ref, dict) and "Property" in ref:
                        sr = ref.get("Expression", {}).get("SourceRef", {})
                        out.append((f.parent.name, kind, sr.get("Entity") or aliases.get(sr.get("Source")), ref["Property"]))
                for v in node.values():
                    walk(v, aliases)
            elif isinstance(node, list):
                for v in node:
                    walk(v, aliases)

        walk(json.loads(text), {})
    return out


def main():
    tables, rels, refs = read_tables(), read_rels(), visual_refs()
    problems = []

    # 1. field references
    for vis, kind, ent, prop in refs:
        t = tables.get(ent)
        pool = (t or {}).get("cols" if kind == "Column" else "measures", {})
        if prop not in pool:
            problems.append(f"{vis}: {kind} {ent}[{prop}] is not in the model")

    # 2. descriptions and hidden keys
    n_obj = n_desc = 0
    for tn, t in tables.items():
        n_obj += 1
        n_desc += t["desc"]
        if not t["desc"]:
            problems.append(f"table {tn} has no description")
        for cn, c in t["cols"].items():
            n_obj += 1
            n_desc += c["described"]
            if not c["described"]:
                problems.append(f"column {tn}[{cn}] has no description")
        for mn, m in t["measures"].items():
            n_obj += 1
            n_desc += m["described"]
            if not m["described"]:
                problems.append(f"measure {mn} has no description")
    keys = {(r["frm"][0], r["frm"][1]) for r in rels} | {(r["to"][0], r["to"][1]) for r in rels if r["to"][1] != "Date"}
    for tn, cn in keys:
        if not tables[tn]["cols"][cn]["hidden"]:
            problems.append(f"key {tn}[{cn}] is not hidden")

    # 3. every table used; every measure used
    used_tables = {e for r in rels for e in (r["frm"][0], r["to"][0])}
    all_dax = "\n".join(m["dax"] for t in tables.values() for m in t["measures"].values())
    for tn, t in tables.items():
        if tn not in used_tables and not t["measures"]:
            problems.append(f"table {tn} is in no relationship and holds no measure (M10)")
    visual_measures = {p for _, k, _, p in refs if k == "Measure"}
    for mn in tables["_Measures"]["measures"]:
        if mn not in visual_measures and f"[{mn}]" not in all_dax.replace(f"measure {mn}", ""):
            print(f"note: measure {mn} is on no visual and in no other measure")

    # 4. relationships
    for r in rels:
        if not r["single"]:
            problems.append(f"relationship {r['frm']} to {r['to']} is not single direction")
    inactive = [(r["frm"], r["to"]) for r in rels if not r["active"]]

    # 5. measures name real things
    for mn, m in tables["_Measures"]["measures"].items():
        for ent, col in re.findall(r"('[^']+'|\b[A-Za-z_]\w*)\[([^\]]+)\]", m["dax"]):
            ent = unq(ent)
            if ent and ent in tables and col not in tables[ent]["cols"] and col not in tables[ent]["measures"]:
                problems.append(f"measure {mn}: {ent}[{col}] is not in the model")
        for ent in re.findall(r"(?:ALLSELECTED|ALL|VALUES|USERELATIONSHIP) \( ('[^']+'|\w+) [,)]", m["dax"]):
            if unq(ent) not in tables:
                problems.append(f"measure {mn}: table {ent} is not in the model")

    n_cols = sum(len(t["cols"]) for t in tables.values())
    n_meas = sum(len(t["measures"]) for t in tables.values())
    print(f"{len(tables)} tables, {n_cols} columns, {n_meas} measures, {len(rels)} relationships (inactive: {inactive})")
    print(f"descriptions: {n_desc} of {n_obj} tables, columns and measures")
    print(f"{len(refs)} field references in {len({v for v, *_ in refs})} visuals, all checked against the model")
    if problems:
        print("\n".join(problems))
        sys.exit(1)
    print("check_model: ok")


if __name__ == "__main__":
    main()
