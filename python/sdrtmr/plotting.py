"""
plotting.py -- Bütün grafiklerde ortak görünüm (renk sırası sabit, ince çizgiler,
silik ızgara). Renk anlamları tüm projede aynı:
    mavi   = referans / teorik / gönderilen
    turuncu= korumasız (TMR'siz, A modülünün ham çıkışı)
    aqua   = TMR'li (oylayıcı çıkışı)
    sarı   = ek seri (ör. analitik tahmin)
"""
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

BLUE, ORANGE, AQUA, YELLOW, MAGENTA, GREEN, VIOLET, RED = (
    "#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647")
SERIES = [BLUE, ORANGE, AQUA, YELLOW, MAGENTA, GREEN, VIOLET, RED]
TEXT, TEXT2, GRID = "#191919", "#666666", "#e6e6e6"

plt.rcParams.update({
    "figure.dpi": 110, "savefig.dpi": 150, "savefig.bbox": "tight",
    "axes.edgecolor": TEXT2, "axes.labelcolor": TEXT, "axes.titlecolor": TEXT,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8,
    "axes.spines.top": False, "axes.spines.right": False,
    "xtick.color": TEXT2, "ytick.color": TEXT2, "lines.linewidth": 1.6,
    "axes.prop_cycle": matplotlib.cycler(color=SERIES), "legend.frameon": False,
    "font.size": 10,
})

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def outdir(name):
    d = os.path.join(ROOT, "results", name)
    os.makedirs(d, exist_ok=True)
    return d


def save(fig, path):
    fig.savefig(path)
    plt.close(fig)
    print("  yazıldı:", os.path.relpath(path, ROOT))
