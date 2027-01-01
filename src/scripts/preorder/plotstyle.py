"""plotstyle.py : one look for every chart the pre-order checks draw (static PNG, light surface)."""
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

SERIES = ['#257de0', '#f47230', '#00b894']       # first three categorical slots (validated as a set)
TEXT, TEXT2, GRID = '#191919', '#666666', '#e6e6e6'
CRIT = '#dc3c3d'


def setup():
    plt.rcParams.update({
        'figure.facecolor': '#ffffff', 'axes.facecolor': '#ffffff', 'savefig.facecolor': '#ffffff',
        'font.size': 9, 'font.family': 'DejaVu Sans', 'text.color': TEXT, 'axes.labelcolor': TEXT2,
        'xtick.color': TEXT2, 'ytick.color': TEXT2, 'axes.edgecolor': GRID, 'axes.linewidth': 0.8,
        'axes.grid': True, 'grid.color': GRID, 'grid.linewidth': 0.6, 'axes.spines.top': False,
        'axes.spines.right': False, 'lines.linewidth': 1.6, 'axes.titlesize': 9.5, 'axes.titleweight': 'bold',
        'axes.titlelocation': 'left', 'legend.frameon': False, 'legend.fontsize': 8, 'figure.dpi': 110,
    })
    return plt


def thresholds(ax, levels=(0.8, 2.0), labels=('0.8 V', '2.0 V')):
    for lv, lb in zip(levels, labels):
        ax.axhline(lv, color=TEXT2, lw=0.7, ls=(0, (4, 3)), zorder=1)
        ax.annotate(lb, xy=(1.0, lv), xycoords=('axes fraction', 'data'), xytext=(2, 0), textcoords='offset points',
                    fontsize=7, color=TEXT2, va='center', ha='left', annotation_clip=False)
