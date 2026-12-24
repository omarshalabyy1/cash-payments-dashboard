"""Draws the model diagram and the Model-view layout from the TMDL files on disk, so they cannot drift from the model.

    python powerbi/diagram.py

Writes docs/star-schema.drawio.svg (an SVG GitHub shows as an image, with the draw.io source in its `content` attribute so
app.diagrams.net can edit it) and cash-collection.SemanticModel/diagramLayout.json (Power BI Desktop opens Model view in the same
arrangement: the two facts in the middle, the dimensions around them). Row counts come from powerbi/numbers.json
(`python analysis/baseline.py --counts`). Needs Pillow and the Segoe UI font (Windows) to measure text.
"""
import html
import json
import re
from pathlib import Path

from PIL import ImageFont

ROOT = Path(__file__).resolve().parent.parent
MODEL = ROOT / "powerbi" / "cash-collection.SemanticModel"
W, FACT_W, HEAD, ROW = 250, 480, 36, 20
FILL = {"Fact": ("#DAE8FC", "#6C8EBF"), "Dimension": ("#D5E8D4", "#82B366"), "Measures": ("#E1D5E7", "#9673A6")}
INK, MUTED = "#0B1220", "#475569"
TYPES = {"int64": "int", "string": "text", "dateTime": "date", "double": "decimal", "decimal": "decimal"}
FONT = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 13)
BOLD = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 14)
FACTS = ("Instalments",)
# top-left corner of every table: Date on top, the fact in the middle, Payment Method on the left, Instalment Status under it,
# the chain Orders > State > Region going right
POS = {"Date": (635, 70), "Instalments": (520, 330), "Payment Method": (150, 330), "Instalment Status": (560, 640),
       "Orders": (1120, 330), "State": (1420, 330), "Region": (1420, 540), "_Measures": (150, 560)}
ROWS = json.loads((ROOT / "powerbi" / "numbers.json").read_text(encoding="utf-8"))  # table name -> row count


def unq(s):
    return s.strip().strip("'").replace("''", "'")


def read_model():
    tables = []
    for f in sorted((MODEL / "definition" / "tables").glob("*.tmdl")):
        text = f.read_text(encoding="utf-8")
        name = unq(re.search(r"^table (.+)$", text, re.M).group(1))
        cols = []
        for m in re.finditer(r"^\tcolumn ('[^']+'|\S+)\n((?:\t\t.*\n)+)", text, re.M):
            props = m.group(2)
            cols.append({"name": unq(m.group(1)), "dtype": re.search(r"dataType: (\w+)", props).group(1),
                         "hidden": "\t\tisHidden\n" in props, "key": "\t\tisKey\n" in props})
        tables.append({"name": name, "cols": cols, "measures": len(re.findall(r"^\tmeasure ", text, re.M)),
                       "tag": re.search(r"lineageTag: (\S+)", text).group(1)})
    rels = []
    for block in re.split(r"\n\n+", (MODEL / "definition" / "relationships.tmdl").read_text(encoding="utf-8").strip()):
        m = re.search(r"fromColumn: (.+?)\.('[^']+'|\S+)\n\ttoColumn: (.+?)\.('[^']+'|\S+)", block)
        rels.append((unq(m.group(1)), unq(m.group(2)), unq(m.group(3)), unq(m.group(4)), "isActive: false" not in block))
    return tables, rels


def box(t):
    n = 1 if t["name"] == "_Measures" else len(t["cols"])
    x, y = POS[t["name"]]
    return x, y, (FACT_W if t["name"] in FACTS else W), HEAD + ROW * n + 8


def edge(a, b, shift=0):
    """Line from the many end (box a) to the one end (box b): straight across when the boxes face each other, else edge to edge."""
    ax, ay, aw, ah = box(a)
    bx, by, bw, bh = box(b)
    oy, ox = min(ay + ah, by + bh) - max(ay, by), min(ax + aw, bx + bw) - max(ax, bx)
    if oy >= 20:
        y = max(ay, by) + oy / 2 + shift
        return ((ax, y), (bx + bw, y)) if bx < ax else ((ax + aw, y), (bx, y))
    if ox >= 20:
        x = max(ax, bx) + ox / 2 + shift
        return ((x, ay), (x, by + bh)) if by < ay else ((x, ay + ah), (x, by))
    acx, bcx = ax + aw / 2, bx + bw / 2
    p, q = min(max(bcx, ax + 30), ax + aw - 30), min(max(acx, bx + 30), bx + bw - 30)
    return ((p, ay), (q, by + bh)) if by < ay else ((p, ay + ah), (q, by))


def write_diagram(tables, rels, out):
    by = {t["name"]: t for t in tables}
    fk = {(a, b) for a, b, _, _, _ in rels}
    pk = {(c, d) for _, _, c, d, _ in rels}
    cells, svg = [], []
    for i, t in enumerate(tables):
        x, y, w, h = box(t)
        role = "Measures" if t["name"] == "_Measures" else "Fact" if t["name"] in FACTS else "Dimension"
        fill, stroke = FILL[role]
        n = ROWS.get(t["name"])
        head = html.escape(t["name"]) + (f' <font style="font-size:11px;font-weight:normal">{n:,} rows</font>' if n else "")
        tid = f"t{i}"
        cells.append(f'<mxCell id="{tid}" value="{html.escape(head, quote=True)}" style="swimlane;fontStyle=1;startSize={HEAD};fillColor={fill};'
                     f'strokeColor={stroke};fontColor={INK};fontFamily=Segoe UI;fontSize=14;html=1;collapsible=0;" vertex="1" parent="1">'
                     f'<mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/></mxCell>')
        svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="#FFFFFF" stroke="{stroke}" stroke-width="1.5"/>'
                   f'<path d="M{x} {y + HEAD}V{y + 6}a6 6 0 0 1 6 -6H{x + w - 6}a6 6 0 0 1 6 6V{y + HEAD}Z" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>'
                   f'<text x="{x + 10}" y="{y + 23}" font-family="Segoe UI" font-size="14" font-weight="bold" fill="{INK}">{html.escape(t["name"])}</text>')
        if n:
            svg.append(f'<text x="{x + 18 + BOLD.getlength(t["name"])}" y="{y + 23}" font-family="Segoe UI" font-size="11" fill="{MUTED}">{n:,} rows</text>')
        rows = [{"name": f"{t['measures']} measures", "dtype": "", "hidden": False, "key": False}] if t["name"] == "_Measures" else t["cols"]
        for j, c in enumerate(rows):
            kind = "PK" if c["key"] or (t["name"], c["name"]) in pk else "FK" if (t["name"], c["name"]) in fk else ""
            typ = TYPES.get(c["dtype"], "")
            hid = c["hidden"] and t["name"] != "_Measures"
            colour = MUTED if hid else INK
            assert 36 + FONT.getlength(c["name"]) + FONT.getlength(typ) + 16 < w, (t["name"], c["name"])
            ry = y + HEAD + ROW * j + 4
            svg.append(f'<text x="{x + 8}" y="{ry + 14}" font-family="Segoe UI" font-size="11" font-weight="bold" fill="{stroke}">{kind}</text>'
                       f'<text x="{x + 36}" y="{ry + 14}" font-family="Segoe UI" font-size="13" font-style="{"italic" if hid else "normal"}" fill="{colour}">{html.escape(c["name"])}</text>'
                       f'<text x="{x + w - 8}" y="{ry + 14}" font-family="Segoe UI" font-size="12" text-anchor="end" fill="{MUTED}">{typ}</text>')
            cells.append(f'<mxCell id="{tid}r{j}.n" value="{html.escape((kind + "  " if kind else "") + c["name"])}" style="text;align=left;verticalAlign=middle;'
                         f'fontFamily=Segoe UI;fontSize=13;fontColor={colour};fontStyle={2 if hid else 0};html=1;spacingLeft=6;" vertex="1" parent="{tid}">'
                         f'<mxGeometry x="0" y="{HEAD + ROW * j + 4}" width="{w - 60}" height="{ROW}" as="geometry"/></mxCell>')
            cells.append(f'<mxCell id="{tid}r{j}.t" value="{typ}" style="text;align=right;verticalAlign=middle;fontFamily=Segoe UI;fontSize=12;'
                         f'fontColor={MUTED};html=1;spacingRight=6;" vertex="1" parent="{tid}">'
                         f'<mxGeometry x="{w - 60}" y="{HEAD + ROW * j + 4}" width="60" height="{ROW}" as="geometry"/></mxCell>')
    ids = {t["name"]: f"t{i}" for i, t in enumerate(tables)}
    seen = {}
    for k, (ft, fc, tt, _, active) in enumerate(rels):
        n_pair = sum(1 for r in rels if (r[0], r[2]) == (ft, tt))
        i_pair = seen.get((ft, tt), 0)
        seen[(ft, tt)] = i_pair + 1
        (x1, y1), (x2, y2) = edge(by[ft], by[tt], (i_pair - (n_pair - 1) / 2) * 70)
        dash = "" if active else "dashArray=6 4;dashed=1;"
        dash_svg = "" if active else ' stroke-dasharray="6 4"'
        cells.append(f'<mxCell id="e{k}" style="edgeStyle=none;rounded=0;html=1;startArrow=ERmany;endArrow=ERmandOne;startFill=0;endFill=0;'
                     f'{dash}strokeColor={MUTED};strokeWidth=1.5;" edge="1" parent="1" source="{ids[ft]}" target="{ids[tt]}">'
                     f'<mxGeometry relative="1" as="geometry"><Array as="points"/><mxPoint x="{x1}" y="{y1}" as="sourcePoint"/>'
                     f'<mxPoint x="{x2}" y="{y2}" as="targetPoint"/></mxGeometry></mxCell>')
        dx, dy = x2 - x1, y2 - y1
        n = (dx * dx + dy * dy) ** 0.5
        ux, uy, px, py = dx / n, dy / n, -dy / n, dx / n
        f = lambda d, p: f"{x1 + ux * d + px * p:.1f} {y1 + uy * d + py * p:.1f}"
        g = lambda d, p: f"{x2 - ux * d + px * p:.1f} {y2 - uy * d + py * p:.1f}"
        svg.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{MUTED}" stroke-width="1.5"{dash_svg}/>'
                   f'<path d="M{f(12, 0)}L{f(0, -7)}M{f(12, 0)}L{f(0, 7)}M{f(12, 0)}L{f(0, 0)}" stroke="{MUTED}" stroke-width="1.5" fill="none"/>'
                   f'<path d="M{g(10, -7)}L{g(10, 7)}M{g(15, -7)}L{g(15, 7)}" stroke="{MUTED}" stroke-width="1.5"/>')
    width, height = 1750, 800
    title = "Cash collection: semantic model"
    key = ("Blue = fact, green = dimension, purple = measures. Crow's foot = many, bar = one. Dashed line = inactive relationship (the order date, used with USERELATIONSHIP). "
           "Italic grey = hidden column. Cash Date has no value for payments that were never confirmed.")
    cells.append(f'<mxCell id="title" value="{html.escape(title)}" style="text;fontSize=26;fontStyle=1;fontFamily=Segoe UI;fontColor={INK};html=1;align=left;" '
                 f'vertex="1" parent="1"><mxGeometry x="40" y="14" width="900" height="36" as="geometry"/></mxCell>')
    cells.append(f'<mxCell id="key" value="{html.escape(key)}" style="text;fontSize=13;fontFamily=Segoe UI;fontColor={MUTED};html=1;align=left;" '
                 f'vertex="1" parent="1"><mxGeometry x="40" y="52" width="1600" height="24" as="geometry"/></mxCell>')
    mx = (f'<mxfile host="app.diagrams.net"><diagram name="Semantic model" id="model"><mxGraphModel dx="0" dy="0" grid="0" gridSize="10" guides="1" '
          f'tooltips="1" connect="1" arrows="1" fold="1" page="0" pageScale="1" pageWidth="{width}" pageHeight="{height}" math="0" shadow="0">'
          f'<root><mxCell id="0"/><mxCell id="1" parent="0"/>{"".join(cells)}</root></mxGraphModel></diagram></mxfile>')
    text = (f'<svg xmlns="http://www.w3.org/2000/svg" version="1.1" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" '
            f'aria-label="Semantic model of the cash collection report: the Instalments fact in the middle, linked to Date twice (cash date active, order date inactive), Payment Method, Instalment Status and the Orders header, which leads to State and Region" '
            f'content="{html.escape(mx, quote=True)}"><rect width="{width}" height="{height}" fill="#FFFFFF"/>'
            f'<text x="40" y="40" font-family="Segoe UI" font-size="26" font-weight="bold" fill="{INK}">{html.escape(title)}</text>'
            f'<text x="40" y="68" font-family="Segoe UI" font-size="13" fill="{MUTED}">{html.escape(key)}</text>{"".join(svg)}</svg>')
    Path(out).write_text(text, encoding="utf-8")


def write_layout(tables, out):
    nodes = [{"location": {"x": round(POS[t["name"]][0] * 0.92, 1), "y": round(POS[t["name"]][1] * 1.5, 1)}, "nodeIndex": t["name"],
              "nodeLineageTag": t["tag"], "size": {"height": 64 + 26 * len(t["cols"]), "width": 234}, "zIndex": i + 1}
             for i, t in enumerate(tables)]
    layout = {"version": "1.1.0", "diagrams": [{"ordinal": 0, "scrollPosition": {"x": 0, "y": 0}, "nodes": nodes, "name": "All tables",
                                                  "zoomValue": 50, "pinKeyFieldsToTop": False, "showExtraHeaderInfo": False,
                                                  "hideKeyFieldsWhenCollapsed": False, "tablesLocked": False}],
              "selectedDiagram": "All tables", "defaultDiagram": "All tables"}
    Path(out).write_text(json.dumps(layout, indent=2), encoding="utf-8")


if __name__ == "__main__":
    tables, rels = read_model()
    assert {t["name"] for t in tables} == set(POS), "POS must name every table of the model"
    write_diagram(tables, rels, ROOT / "docs" / "star-schema.drawio.svg")
    write_layout(tables, MODEL / "diagramLayout.json")
    print(f"{len(tables)} tables, {len(rels)} relationships -> docs/star-schema.drawio.svg, diagramLayout.json")
