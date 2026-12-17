"""Draw the output shaft detail sheet (A3, first angle) from the design record."""
from contextlib import contextmanager
from math import asin, cos, hypot, pi, tan

import ezdxf
from ezdxf.enums import MTextLineAlignment, TextEntityAlignment as Al

PART, THIN, AXIS, HATCH, FRAME, DIM = "NET_DAM", "NET_MANH", "DUONG_TAM", "MAT_CAT", "KHUNG", "KICH_THUOC"
APP = "RFCAD"  # extended data on every entity: the design part it shows
SCALES = [1, 0.5, 0.4, 0.25, 0.2]
X0, X1, Y0, Y1 = 25, 415, 5, 292  # frame on A3, binding edge on the left


def vn(x, nd=3):
    s = f"{x:.{nd}f}"
    return (s.rstrip("0").rstrip(".") if nd else s).replace(".", ",")


def scale_name(s):
    return f"1:{vn(1 / s)}"


def draw(rec, path):
    sh = rec["shaft"]
    s = next(k for k in SCALES if sh["length"] * k <= 250)
    doc = ezdxf.new("R2018", setup=["linetypes"], units=4)
    doc.header["$MEASUREMENT"] = 1
    doc.styles.add("CHU", font="arial.ttf")
    for name, color, lw, lt in ((PART, 7, 50, "Continuous"), (THIN, 7, 18, "Continuous"), (AXIS, 1, 18, "CENTER"),
                                (HATCH, 8, 13, "Continuous"), (FRAME, 7, 50, "Continuous"), (DIM, 5, 18, "Continuous")):
        doc.layers.add(name, color=color, lineweight=lw, linetype=lt)
    doc.appids.add(APP)
    doc.header["$LTSCALE"] = 0.35
    ds = doc.dimstyles.new("TCVN")
    for k, v in dict(dimtxsty="CHU", dimtxt=3.5, dimasz=3, dimexe=1.5, dimexo=0, dimgap=0.8, dimtad=1, dimtih=0, dimtoh=0,
                     dimdec=1, dimzin=8, dimdsep=ord(","), dimlfac=1 / s, dimtfac=0.6, dimtdec=3, dimtzin=8, dimclrd=5, dimclre=5, dimclrt=7).items():
        setattr(ds.dxf, k, v)
    S = Sheet(doc, s, rec)
    S.front()
    S.sections()
    with S.part("sheet"):
        S.notes()
        S.title()
    doc.set_modelspace_vport(height=310, center=(210, 148))
    doc.saveas(path)
    return doc


class Sheet:
    def __init__(self, doc, s, rec):
        self.m, self.s, self.rec, self.sh = doc.modelspace(), s, rec, rec["shaft"]
        self.ox = X0 + (X1 - X0 - self.sh["length"] * s) / 2
        self.oy = 195

    @contextmanager
    def part(self, name):
        n = len(self.m)
        yield
        for e in self.m[n:]:
            e.set_xdata(APP, [(1000, name)])

    # helpers
    def line(self, a, b, layer=THIN):
        self.m.add_line(a, b, dxfattribs={"layer": layer})

    def text(self, txt, at, h=3.5, align=Al.LEFT, rot=0, layer=THIN):
        self.m.add_text(txt, height=h, rotation=rot, dxfattribs={"layer": layer, "style": "CHU"}).set_placement(at, align=align)

    def hdim(self, p1, p2, y, text="<>", dev=None):
        self._dim(p1, p2, (p1[0], y), 0, text, dev)

    def _dim(self, p1, p2, base, angle, text, dev, outside=None):
        d = self.m.add_linear_dim(base=base, p1=p1, p2=p2, angle=angle, dimstyle="TCVN", text=text, override={"dimgap": 1.5} if dev else None, dxfattribs={"layer": DIM})
        if dev:
            d.set_tolerance(dev[0], -dev[1], hfactor=0.6, align=MTextLineAlignment.MIDDLE, dec=3)
        if outside is not None:  # vertical dimension, text standing above the extension line
            n = len(text.replace("%%c", "Ø").replace("<>", "00")) * 2.1 + (8 if dev else 0)
            x, y = base[0], outside
            d.set_location((x - 3.3, y + 2 + n / 2), relative=False, leader=False)
            self.line((x, max(p1[1], p2[1])), (x, y + 3 + n), DIM)
        d.render()

    def arrow(self, tip, dx, dy, n=2.5):
        L = hypot(dx, dy)
        ux, uy = dx / L * n, dy / L * n
        self.m.add_solid([tip, (tip[0] - ux - uy * .17, tip[1] - uy + ux * .17), (tip[0] - ux + uy * .17, tip[1] - uy - ux * .17)], dxfattribs={"layer": DIM})

    def X(self, x):
        return self.ox + x * self.s

    def outline(self, i, sign):
        """One step of the contour; consecutive steps share their end point."""
        s, c, r, st = self.s, self.sh["chamfer"], self.sh["fillet"], self.sh["steps"]
        x0, L, rad, pts = st[i]["x"], st[i]["l"], st[i]["d"] / 2, []
        add = lambda x, y, b=0: pts.append((self.X(x), self.oy + sign * y * s, sign * b))
        left, right = (st[j]["d"] / 2 if 0 <= j < len(st) else None for j in (i - 1, i + 1))
        if left is None:
            add(0, 0)
            add(0, rad - c)
            add(c, rad)
        elif left < rad:
            add(x0, left + r)
            add(x0, rad)
        else:
            add(x0, rad + r, 0.41421356)
            add(x0 + r, rad)
        if right is None:
            add(x0 + L - c, rad)
            add(x0 + L, rad - c)
            add(x0 + L, 0)
        elif right > rad:
            add(x0 + L - r, rad, 0.41421356)
            add(x0 + L, rad + r)
        else:
            add(x0 + L, rad)
            add(x0 + L, right + r)
        self.m.add_lwpolyline(pts, format="xyb", dxfattribs={"layer": PART})

    def front(self):
        s, oy, st, sh, c = self.s, self.oy, self.sh["steps"], self.sh, self.sh["chamfer"]
        top, low = (oy + q * max(x["d"] for x in st) / 2 * s for q in (1, -1))
        end = [(self.X(x), oy - (d / 2 - c) * s) for x, d in ((0, st[0]["d"]), (sh["length"], st[-1]["d"]))]
        # left end of each step on the lower contour, for length dimensions
        feet = [end[0]] + [(self.X(x["x"]), oy - x["d"] / 2 * s) for x in st[1:]] + [end[1]]
        for i, x in enumerate(st):
            with self.part(x["role"]):
                self.step(i, x, top, low, feet)
        for k in sh["keys"]:
            with self.part("key_" + k["tag"]):
                self.keyway(k, low)
        with self.part("shaft"):
            self.line((self.X(0) - 6, oy), (self.X(sh["length"]) + 6, oy), AXIS)
            self.hdim(end[0], end[1], low - 31)

    def step(self, i, x, top, low, feet):
        s, oy, st, sh = self.s, self.oy, self.sh["steps"], self.sh
        role, r, first, last = x["role"], x["d"] / 2 * s, i == 0, i == len(st) - 1
        self.outline(i, 1)
        self.outline(i, -1)
        for cx in ([sh["chamfer"]] if first else []) + ([sh["length"] - sh["chamfer"]] if last else []):
            self.line((self.X(cx), oy - r), (self.X(cx), oy + r), PART)
        for j, at in ((i - 1, x["x"]), (i + 1, x["x"] + x["l"])):  # the larger step owns the shoulder face
            if 0 <= j < len(st) and st[j]["d"] < x["d"]:
                h = st[j]["d"] / 2 * s
                self.line((self.X(at), oy - h), (self.X(at), oy + h), PART)
        # diameter: text stands above the outline, extension side up
        mid = self.X(x["x"] + x["l"] * (0.5 if role in ("collar", "bearing_a") else 0.25))
        t = x["tol"]
        self._dim((mid, oy - r), (mid, oy + r), (mid, oy), 90, f"%%c<>{t['fit']}" if t else "%%c<>", t and t["dev"], top)
        self.hdim(feet[i], feet[i + 1], low - 22, "(<>)" if role == "bearing_b" else "<>")
        # surface mark and geometric tolerance in the upper band
        gdt = {"bearing_a": ("cyl", "0,005", ""), "gear": ("run", "0,025", "A-B"), "bearing_b": ("cyl", "0,005", ""), "coupling": ("run", "0,03", "A-B")}
        if role in gdt:
            fx, fy = self.X(x["x"] + x["l"] * (0.85 if first else 0.7)), top + 31 + (16 if role == "gear" else 0)
            self.frame(fx, fy, oy + r, *gdt[role], left=first)
            # ISO 1302 allows the surface mark on top of the tolerance frame
            self.rough(fx - 13 if first else fx + 6, fy + 7, "Ra 0,8" if role.startswith("bearing") else "Ra 1,6")
        if role.startswith("bearing"):  # datum
            py = oy - r
            self.m.add_solid([(mid - 1.6, py - 2.6), (mid + 1.6, py - 2.6), (mid, py)], dxfattribs={"layer": DIM})
            self.line((mid, py - 2.6), (mid, py - 4.5))
            self.m.add_lwpolyline([(mid - 2.5, py - 9.5), (mid + 2.5, py - 9.5), (mid + 2.5, py - 4.5), (mid - 2.5, py - 4.5)], close=True, dxfattribs={"layer": THIN})
            self.text(role[-1].upper(), (mid, py - 7), 3.5, Al.MIDDLE_CENTER)
        if last:  # chamfer note
            c = (self.X(sh["length"] - sh["chamfer"] / 2), oy + r - sh["chamfer"] / 2 * s)
            self.line(c, (c[0] + 8, c[1] + 8))
            self.line((c[0] + 8, c[1] + 8), (c[0] + 20, c[1] + 8))
            self.text(f"{vn(sh['chamfer'])}×45°", (c[0] + 9, c[1] + 9))

    def keyway(self, k, low):
        s, oy, st = self.s, self.oy, self.sh["steps"][k["step"]]
        hb, a, b = k["b"] / 2 * s, self.X(k["x"] + k["b"] / 2), self.X(k["x"] + k["l"] - k["b"] / 2)
        self.m.add_lwpolyline([(a, oy - hb), (b, oy - hb, 1), (b, oy + hb), (a, oy + hb, 1)], format="xyb", close=True, dxfattribs={"layer": PART})
        a, b, r = (self.X(k["x"]), oy), (self.X(k["x"] + k["l"]), oy), st["d"] / 2 * s
        self.hdim(a, b, low - 13)
        self.offset((self.X(st["x"]), oy - r), a, low - 13)
        cx = self.X(k["x"] + k["l"] * 0.5)  # cutting plane at mid keyway
        for sg in (1, -1):
            self.line((cx, oy + sg * (r + 1)), (cx, oy + sg * (r + 6)), PART)
            self.line((cx, oy + sg * (r + 5)), (cx + 5, oy + sg * (r + 5)))
            self.arrow((cx + 5, oy + sg * (r + 5)), 1, 0)
            self.text(k["tag"], (cx - 1.2, oy + sg * (r + 3.5)), 5, Al.MIDDLE_RIGHT)

    def offset(self, a, b, y):
        d = self.m.add_linear_dim(base=(a[0], y), p1=a, p2=b, dimstyle="TCVN", text="<>", dxfattribs={"layer": DIM})
        d.set_location((a[0] - 4, y + 2.6), relative=False, leader=False)
        d.render()

    def rough(self, x, y, txt):
        h = 4
        self.line((x - h * .5, y + h * .87), (x, y))
        self.line((x, y), (x + h, y + h * 1.73))
        self.line((x + h, y + h * 1.73), (x + h + 11, y + h * 1.73))
        self.line((x - h * .5, y + h * .87), (x + h * .5, y + h * .87))
        self.text(txt, (x + h + .5, y + h * 1.73 - 3.2), 2.5)

    def frame(self, x, y, surface, sym, val, ref, left=False):
        cells = [7, 12] + ([10] if ref else [])
        w = sum(cells)
        bx = x - w if left else x
        self.m.add_lwpolyline([(bx, y), (bx + w, y), (bx + w, y + 7), (bx, y + 7)], close=True, dxfattribs={"layer": THIN})
        cx = bx
        for c in cells[:-1]:
            cx += c
            self.line((cx, y), (cx, y + 7))
        mx, my = bx + 3.5, y + 3.5
        if sym == "run":
            self.line((mx - 1.8, my - 2), (mx + 1.8, my + 2))
            self.arrow((mx + 1.8, my + 2), 1.8, 2, 2)
        elif sym == "cyl":
            self.m.add_circle((mx, my), 1.3, dxfattribs={"layer": THIN})
            for q in (-1, 1):
                self.line((mx - 1.2 + q * 1.4, my - 2.3), (mx + 1.2 + q * 1.4, my + 2.3))
        else:
            for q, hw in ((-1.2, 1.5), (0, 2.5), (1.2, 1.5)):
                self.line((mx - hw, my + q), (mx + hw, my + q))
        self.text(val, (bx + 13, my), 3, Al.MIDDLE_CENTER)
        if ref:
            self.text(ref, (bx + 24, my), 3, Al.MIDDLE_CENTER)
        self.line((x, y), (x, surface))
        self.arrow((x, surface), 0, surface - y)

    def sections(self):
        for k, cx in zip(self.sh["keys"], (80, 170)):
            with self.part("key_" + k["tag"]):
                self.section(k, cx)

    def section(self, k, cx):
        s = self.s
        cy, r, hb, xk = 62, k["d"] / 2 * s, k["b"] / 2 * s, (k["depth"] - k["d"] / 2) * s
        a = asin(hb / r)
        p = [(r * cos(a), hb, tan((2 * pi - 2 * a) / 4)), (r * cos(a), -hb, 0), (xk, -hb, 0), (xk, hb, 0)]
        p = [(cx + x, cy + y, b) for x, y, b in p]
        self.m.add_lwpolyline(p, format="xyb", close=True, dxfattribs={"layer": PART})
        h = self.m.add_hatch(dxfattribs={"layer": HATCH})
        h.set_pattern_fill("ANSI31", scale=0.7)
        h.paths.add_polyline_path(p, is_closed=True)
        self.line((cx - r - 4, cy), (cx + r + 4, cy), AXIS)
        self.line((cx, cy - r - 4), (cx, cy + r + 4), AXIS)
        self.text(f"{k['tag']}-{k['tag']}", (cx, cy + r + 20), 5, Al.MIDDLE_CENTER)
        self.hdim((cx - r, cy), (cx + xk, cy - hb), cy - r - 12, "<>", k["depth_dev"])
        px = cx + r + 10
        self._dim((cx + r * cos(a), cy - hb), (cx + r * cos(a), cy + hb), (px, cy), 90, "<>N9", k["b_dev"], cy + hb)
        self.symmetry(px, cy - hb, "0,05")

    def symmetry(self, x, y, val):
        self.line((x, y), (x, y - 12))
        self.line((x, y - 12), (x + 3, y - 12))
        fx, fy = x + 3, y - 15.5
        self.m.add_lwpolyline([(fx, fy), (fx + 29, fy), (fx + 29, fy + 7), (fx, fy + 7)], close=True, dxfattribs={"layer": THIN})
        for q in (7, 19):
            self.line((fx + q, fy), (fx + q, fy + 7))
        for q, hw in ((-1.2, 1.5), (0, 2.5), (1.2, 1.5)):
            self.line((fx + 3.5 - hw, fy + 3.5 + q), (fx + 3.5 + hw, fy + 3.5 + q))
        self.text(val, (fx + 13, fy + 3.5), 3, Al.MIDDLE_CENTER)
        self.text("A-B", (fx + 24, fy + 3.5), 3, Al.MIDDLE_CENTER)

    def notes(self):
        x, y = 240, 118
        self.text("YÊU CẦU KỸ THUẬT", (x + 45, y), 5)
        for i, n in enumerate((
                "1. Vật liệu: thép 45, tôi cải thiện đạt độ rắn HB 192…240.",
                "2. Dung sai kích thước không chỉ dẫn: trục h14, còn lại ±IT14/2.",
                f"3. Bán kính góc lượn không chỉ dẫn R{vn(self.sh['fillet'])}; vát mép hai đầu {vn(self.sh['chamfer'])}×45°.",
                "4. Bề mặt không chỉ dẫn độ nhám: Ra 6,3.",
                "5. Làm sạch bavia, cạnh sắc; bôi dầu chống gỉ sau khi gia công.")):
            self.text(n, (x, y - 8 - i * 6), 3)

    def title(self):
        box = lambda x, y, w, h: self.m.add_lwpolyline([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], close=True, dxfattribs={"layer": FRAME})
        box(X0, Y0, X1 - X0, Y1 - Y0)
        x, y = X1 - 180, Y0
        box(x, y, 180, 40)
        for a, b in (((0, 10), (180, 10)), ((0, 20), (60, 20)), ((0, 30), (60, 30)), ((60, 0), (60, 40)), ((25, 10), (25, 40)), ((135, 0), (135, 40)), ((135, 25), (180, 25))):
            self.line((x + a[0], y + a[1]), (x + b[0], y + b[1]), FRAME)
        t = lambda txt, dx, dy, h=3.5: self.text(txt, (x + dx, y + dy), h, Al.MIDDLE_CENTER)
        t("Người vẽ", 12.5, 35, 3)
        t("Kiểm tra", 12.5, 25, 3)
        t("Ngày", 12.5, 15, 3)
        t("ready_for_cad", 30, 5, 3)
        t("TRỤC RA", 97.5, 28, 7)
        t("Hộp giảm tốc 1 cấp bánh răng trụ", 97.5, 16, 3)
        t(self.sh["material"], 97.5, 5)
        t(f"Tỉ lệ {scale_name(self.s)}", 157.5, 32.5)
        t(f"{vn(self.sh['mass_kg'], 2)} kg", 157.5, 17.5)
        t("Tờ 1 / 1", 157.5, 5)
