import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from ezdxf.addons.drawing import Frontend, RenderContext
from ezdxf.addons.drawing.config import BackgroundPolicy, ColorPolicy, Configuration
from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
from ezdxf.addons.drawing.matplotlib import to_matplotlib_path
from matplotlib.patches import PathPatch


class Backend(MatplotlibBackend):
    def draw_filled_paths(self, paths, properties):
        # ezdxf guesses holes from bounding boxes, which fills half of "Ø"; font outlines already wind correctly
        self.ax.add_patch(PathPatch(to_matplotlib_path(paths, detect_holes=False),
                                    color=properties.color, linewidth=0, zorder=self._get_z()))


def render(doc, *paths):
    """Plot the sheet at true size."""
    w, h = doc.header["$LIMMAX"][:2]
    doc.styles.get("ISO_TEXT").dxf.font = "LiberationSans-Regular.ttf"  # same metrics as Arial, present on Linux
    fig = plt.figure(figsize=(w / 25.4, h / 25.4))
    ax = fig.add_axes([0, 0, 1, 1])
    cfg = Configuration(background_policy=BackgroundPolicy.WHITE, color_policy=ColorPolicy.BLACK, lineweight_scaling=2.5)
    Frontend(RenderContext(doc), Backend(ax, adjust_figure=False), config=cfg).draw_layout(doc.modelspace(), finalize=True)
    ax.set_xlim(0, w)
    ax.set_ylim(0, h)
    for p in paths:
        fig.savefig(p, dpi=130)
    plt.close(fig)
