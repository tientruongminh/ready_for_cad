"""SVG of the saved DXF for the page. Each group carries the part name stored in the DXF."""
from ezdxf import bbox, recover
from ezdxf.addons.drawing import Frontend, RenderContext
from ezdxf.addons.drawing.backend import Backend
from ezdxf.addons.drawing.config import ColorPolicy, Configuration
from ezdxf.npshapes import single_paths

from .sheet import PART
from .verify import part_of


class Svg(Backend):
    def __init__(self, height):
        super().__init__()
        self.out, self.h = [], height

    def enter_entity(self, e, p):
        if not self.entity_stack:
            self.out.append(f'<g data-part="{part_of(e) or ""}">')
        super().enter_entity(e, p)

    def exit_entity(self, e):
        super().exit_entity(e)
        if not self.entity_stack:
            self.out.append("</g>")

    def stroke(self, d, p):
        self.out.append(f'<path class="l" d="{d}" stroke-width="{p.lineweight:.2f}"/>')

    def draw_line(self, a, b, p):
        self.stroke(self.poly([a, b]), p)

    def draw_solid_lines(self, lines, p):
        self.stroke("".join(self.poly(x) for x in lines), p)

    def draw_path(self, path, p):
        self.stroke(self.poly(path.flattening(0.02)), p)

    def draw_filled_paths(self, paths, p):
        rings = [list(x.flattening(0.02)) for x in single_paths(paths)]  # an accented letter is several outlines
        rings = [r for r in rings if r]
        if not rings:
            return
        if self.current_entity.dxftype() in ("TEXT", "MTEXT"):  # letters are too thin to click
            xs, ys = zip(*((v.x, v.y) for r in rings for v in r))
            self.out.append(self.rect(min(xs) - .5, min(ys) - .5, max(xs) + .5, max(ys) + .5))
        self.out.append(f'<path class="f" d="{"".join(self.poly(r) + "Z" for r in rings)}"/>')

    def draw_filled_polygon(self, points, p):
        self.out.append(f'<path class="f" d="{self.poly(points.vertices())}Z"/>')

    def draw_point(self, pos, p):
        pass

    def draw_image(self, data, p):
        pass

    def set_background(self, color):
        pass

    def clear(self):
        self.out.clear()

    def poly(self, pts):
        return "M" + "L".join(f"{v.x:.2f} {self.h - v.y:.2f}" for v in pts)

    def rect(self, x0, y0, x1, y1):
        return f'<rect class="h" x="{x0:.2f}" y="{self.h - y1:.2f}" width="{x1 - x0:.2f}" height="{y1 - y0:.2f}"/>'


def to_svg(dxf):
    doc, _ = recover.readfile(dxf)
    doc.styles.get("ISO_TEXT").dxf.font = "LiberationSans-Regular.ttf"
    (w, h), m = doc.header["$LIMMAX"][:2], doc.modelspace()
    b = Svg(h)
    Frontend(RenderContext(doc), b, config=Configuration(color_policy=ColorPolicy.BLACK)).draw_layout(m)
    # clickable areas under the lines: whole steps first, closed shapes (keyways, sections) above them
    shapes = [e for e in m.query("LWPOLYLINE") if e.dxf.layer == PART]
    steps = {}
    for e in shapes:
        if not e.closed:
            steps.setdefault(part_of(e), []).append(e)
    hits = list(steps.items()) + [(part_of(e), [e]) for e in shapes if e.closed]
    areas = []
    for part, es in hits:
        x = bbox.extents(es)
        areas.append(f'<g data-part="{part}">{b.rect(x.extmin.x, x.extmin.y, x.extmax.x, x.extmax.y)}</g>')
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:g} {h:g}">{"".join(areas + b.out)}</svg>'
