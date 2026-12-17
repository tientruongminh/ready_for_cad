"""One drawing call, two files: the same sheet as DXF (real dimensions, attributes) and as PDF (real text)."""
import math

import ezdxf
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

MM = 72 / 25.4
FONT_DIR = "/usr/share/fonts/truetype/liberation/LiberationSans-"
W, H = 420, 297
WIDTH = {"OUTLINE": .35, "THIN": .18, "CENTRE": .18, "DIM": .18, "FRAME": .5, "TEXT": .18}


def fonts():
    if "Desk" not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont("Desk", FONT_DIR + "Regular.ttf"))
        pdfmetrics.registerFont(TTFont("Desk-Bold", FONT_DIR + "Bold.ttf"))


class Paper:
    """A3 landscape. Coordinates are paper mm from the lower left corner."""

    def __init__(self, pdf, scale=1):
        fonts()
        self.s = scale  # paper mm per real mm
        self.doc = ezdxf.new("R2010", setup=True)
        self.doc.units = ezdxf.units.MM
        for name, w in WIDTH.items():
            self.doc.layers.add(name, lineweight=int(w * 100), linetype="CENTER" if name == "CENTRE" else "Continuous")
        self.doc.styles.add("DESK", font="LiberationSans-Regular.ttf")
        st = self.doc.dimstyles.new("DESK")
        for k, v in dict(dimtxt=2.5, dimasz=2.2, dimexe=1, dimexo=1, dimgap=.7, dimlfac=1 / scale, dimdec=0, dimtad=1, dimdsep=ord("."), dimtxsty="DESK").items():
            st.set_dxf_attrib(k, v)
        self.m = self.doc.modelspace()
        self.c = canvas.Canvas(str(pdf), pagesize=(W * MM, H * MM))
        self.c.scale(MM, MM)
        self.c.setLineJoin(1)

    def line(self, pts, layer="OUTLINE", close=False):
        pts = [tuple(p[:2]) for p in pts]
        self.m.add_lwpolyline(pts, close=close, dxfattribs={"layer": layer})
        self.c.setLineWidth(WIDTH[layer])
        self.c.setDash([6, 1.5, 1.5, 1.5] if layer == "CENTRE" else [])
        p = self.c.beginPath()
        p.moveTo(*pts[0])
        for q in pts[1:]:
            p.lineTo(*q)
        if close:
            p.close()
        self.c.drawPath(p)

    def rect(self, x, y, w, h, layer="OUTLINE"):
        self.line([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], layer, True)

    def circle(self, x, y, r, layer="OUTLINE"):
        self.m.add_circle((x, y), r, dxfattribs={"layer": layer})
        self.c.setLineWidth(WIDTH[layer])
        self.c.setDash([])
        self.c.circle(x, y, r)

    def text(self, s, x, y, h=2.5, align="left", bold=False, rot=0, dxf=True):
        s = str(s)
        size = h / .716  # cap height to font size
        if dxf:
            from ezdxf.enums import TextEntityAlignment as A
            self.m.add_text(s, height=h, rotation=rot, dxfattribs={"layer": "TEXT", "style": "DESK"}).set_placement(
                (x, y), align={"left": A.LEFT, "centre": A.CENTER, "right": A.RIGHT}[align])
        c = self.c
        c.saveState()
        c.translate(x, y)
        c.rotate(rot)
        c.setFont("Desk-Bold" if bold else "Desk", size)
        {"left": c.drawString, "centre": c.drawCentredString, "right": c.drawRightString}[align](0, 0, s)
        c.restoreState()

    def dim(self, p1, p2, at, vertical=False, pre="", pdf_text=None, role=None):
        """Linear dimension. `at` is the y (or x) of the dimension line. `pdf_text` lets the sample issue a PDF that differs from its DXF."""
        a, b = (p1[1], p2[1]) if vertical else (p1[0], p2[0])
        real = round(abs(b - a) / self.s, 1)
        base = (at, p1[1]) if vertical else (p1[0], at)
        d = self.m.add_linear_dim(base=base, p1=p1, p2=p2, angle=90 if vertical else 0, dimstyle="DESK", text=f"{pre}<>" if pre else "<>", dxfattribs={"layer": "DIM"})
        d.render()
        if role:
            self.doc.appids.add("DESK") if "DESK" not in self.doc.appids else None
            d.dimension.set_xdata("DESK", [(1000, role)])
        c = self.c
        c.setLineWidth(.18)
        c.setDash([])
        lo, hi = sorted((a, b))
        flip = (lambda u, v: (v, u)) if vertical else (lambda u, v: (u, v))
        for p in (p1, p2):
            q, off = flip(*p) if vertical else p, 0
            u, v = q
            sgn = 1 if at > v else -1
            c.line(*flip(u, v + sgn), *flip(u, at + sgn))
        out = hi - lo < 7
        if out:
            c.line(*flip(lo - 5, at), *flip(hi + 5, at))
        else:
            c.line(*flip(lo, at), *flip(hi, at))
        for u, sg in ((lo, 1), (hi, -1)):
            sg = -sg if out else sg
            p = c.beginPath()
            p.moveTo(*flip(u, at))
            p.lineTo(*flip(u + sg * 2.2, at + .37))
            p.lineTo(*flip(u + sg * 2.2, at - .37))
            p.close()
            c.drawPath(p, fill=1, stroke=0)
        s = pdf_text or f"{pre}{real:g}"
        mid = (lo + hi) / 2
        if vertical:
            self.text(s, at - .9, mid, 2.5, "centre", rot=90, dxf=False)
        else:
            self.text(s, mid, at + .9, 2.5, "centre", dxf=False)

    def balloon(self, n, tip, at):
        dx, dy = tip[0] - at[0], tip[1] - at[1]
        d = math.hypot(dx, dy)
        self.line([(at[0] + dx / d * 3.2, at[1] + dy / d * 3.2), tip], "THIN")
        self.circle(*at, 3.2, "THIN")
        self.text(n, at[0], at[1] - 1.1, 2.2, "centre")

    def table(self, x, y, widths, rows, h=5, size=2, head=True):
        """Ruled table growing down from (x, y). -> y of its lower edge."""
        total = sum(widths)
        for i, row in enumerate(rows):
            self.line([(x, y - i * h), (x + total, y - i * h)], "THIN")
            u = x
            for w, cell in zip(widths, row):
                self.text(cell, u + 1.2, y - (i + 1) * h + (h - size) / 2, size, bold=head and i == 0)
                u += w
        end, u = y - len(rows) * h, x
        self.line([(x, end), (x + total, end)], "THIN")
        for w in [0, *widths]:
            u += w
            self.line([(u, y), (u, end)], "THIN")
        return end

    def title(self, t, revisions, refs=()):
        """Frame, title block, revision table and reference drawings. The DXF title block is a block with attributes, as CAD offices use."""
        self.rect(10, 10, W - 20, H - 20, "FRAME")
        x, y, w = W - 10 - 170, 10, 170
        self.rect(x, y, w, 40, "FRAME")
        cells = [("PROJECT", t["project"], 0, 30, 110, 10), ("SCALE", t["scale"], 110, 30, 30, 10), ("SIZE", "A3", 140, 30, 30, 10),
                 ("TITLE", t["title"], 0, 18, 170, 12), ("DRAWN", t["drawn"], 0, 9, 40, 9), ("CHECKED", t["checked"], 40, 9, 40, 9), ("DATE", t["date"], 80, 9, 40, 9),
                 ("STATUS", t["status"], 120, 9, 50, 9), ("DRAWING NO", t["number"], 0, 0, 120, 9), ("REV", t["rev"], 120, 0, 20, 9), ("SHEET", "1 OF 1", 140, 0, 30, 9)]
        block = self.doc.blocks.new("TITLE")
        values = {}
        for label, value, cx, cy, cw, ch in cells:
            self.rect(x + cx, y + cy, cw, ch, "THIN")
            self.text(label, x + cx + 1, y + cy + ch - 2.4, 1.4)
            big = 3.2 if label in ("TITLE", "DRAWING NO", "REV") else 2.3
            self.text(value, x + cx + 2, y + cy + 1.6, big, bold=big > 3, dxf=False)
            tag = label.replace(" ", "_")
            block.add_attdef(tag, (cx + 2, cy + 1.6), dxfattribs={"height": big, "style": "DESK"})
            values[tag] = value
        self.m.add_blockref("TITLE", (x, y), dxfattribs={"layer": "FRAME"}).add_auto_attribs(values)
        self.table(x, y + 40 + 5 * (len(revisions) + 1), [12, 24, 104, 30], [("REV", "DATE", "REVISION DESCRIPTION", "APPROVED"), *revisions], 5, 1.9)
        if refs:
            self.table(x - 108, y + 5 * (len(refs) + 1), [38, 54, 16], [("REFERENCE DRAWING", "TITLE", "AT REV"), *refs], 5, 1.9)

    def note(self, x, y, lines, title="NOTES"):
        self.text(title, x, y, 2.5, bold=True)
        for i, s in enumerate(lines, 1):
            self.text(f"{i}. {s}", x, y - 4.6 * i, 2.1)

    def save(self, dxf):
        self.doc.saveas(str(dxf))
        self.c.save()


def project(shape, normal, xdir, hidden=False):
    """Hidden-line removal -> visible edges as polylines in view coordinates."""
    from cadquery import Edge
    from OCP.BRepLib import BRepLib
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
    from OCP.HLRAlgo import HLRAlgo_Projector
    from OCP.HLRBRep import HLRBRep_Algo, HLRBRep_HLRToShape
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS
    algo = HLRBRep_Algo()
    algo.Add(shape.wrapped)
    algo.Projector(HLRAlgo_Projector(gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(*normal), gp_Dir(*xdir))))
    algo.Update()
    algo.Hide()
    to = HLRBRep_HLRToShape(algo)
    out = []
    for c in (to.VCompound(), to.OutLineVCompound()):
        if c is None or c.IsNull():
            continue
        BRepLib.BuildCurves3d_s(c)
        ex = TopExp_Explorer(c, TopAbs_EDGE)
        while ex.More():
            e = Edge(TopoDS.Edge_s(ex.Current()))
            n = 1 if e.geomType() == "LINE" else 14
            out.append([(p.x, p.y) for p in e.positions([i / n for i in range(n + 1)])])
            ex.Next()
    return out
