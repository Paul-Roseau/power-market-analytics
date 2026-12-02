"""Indicateurs de marché : prix négatifs et nuls, spreads, prix capté par le solaire, comparaison de zones."""
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker

# Couleurs des graphiques (les mêmes que dans energy-trading-analytics)
FOND = '#fcfcfb'
ENCRE = '#0b0b0b'
ENCRE_2 = '#52514e'
GRIS = '#898781'
GRILLE = '#e1e0d9'
AXE = '#c3c2b7'
BLEU = '#2a78d6'
ORANGE = '#eb6834'
VERT = '#1baf7a'

plt.rcParams.update({
    'figure.facecolor': FOND, 'axes.facecolor': FOND, 'savefig.facecolor': FOND,
    'font.size': 10, 'text.color': ENCRE,
    'axes.edgecolor': AXE, 'axes.linewidth': 0.8, 'axes.labelcolor': ENCRE_2,
    'axes.titlesize': 11, 'axes.titleweight': 'bold', 'axes.titlelocation': 'left',
    'axes.titlepad': 10, 'axes.spines.top': False, 'axes.spines.right': False,
    'axes.grid': True, 'axes.grid.axis': 'y', 'axes.axisbelow': True, 'grid.color': GRILLE, 'grid.linewidth': 0.6,
    'xtick.color': AXE, 'ytick.color': AXE, 'xtick.labelcolor': ENCRE_2,
    'ytick.labelcolor': ENCRE_2, 'xtick.labelsize': 9, 'ytick.labelsize': 9,
    'legend.frameon': False, 'legend.fontsize': 9, 'legend.labelcolor': ENCRE_2,
    'savefig.dpi': 160,
})


def price_stats(prices_utc, tz) -> pd.Series:
    loc = prices_utc.tz_convert(tz)
    d = loc.groupby(loc.index.date).agg(['min', 'max'])
    return pd.Series({
        'mean price (€/MWh)': loc.mean(),
        'negative prices (% of time)': (loc < 0).mean() * 100,
        'zero prices (% of time)': (loc.abs() < 0.005).mean() * 100,
        'minimum price (€/MWh)': loc.min(),
        'maximum price (€/MWh)': loc.max(),
        'mean daily spread (€/MWh)': (d['max'] - d['min']).mean(),
    })


def _hourly(x):
    return x.resample('h').mean()


def solar_capture(prices_utc, gen_wide, tz) -> pd.DataFrame:
    """Prix capté par le solaire et taux de capture, par mois (calcul au pas horaire)."""
    if gen_wide is None or 'Solar' not in gen_wide.columns:
        return pd.DataFrame()
    df = pd.concat([_hourly(prices_utc).rename('price'), _hourly(gen_wide['Solar']).rename('solar')],
                   axis=1, join='inner').dropna()
    df = df.tz_convert(tz)
    month = df.index.strftime('%Y-%m')
    out = df.groupby(month).apply(lambda g: pd.Series({
        'mean price (€/MWh)': g['price'].mean(),
        'solar capture price (€/MWh)': (g['price'] * g['solar']).sum() / g['solar'].sum(),
    }))
    out['capture rate (%)'] = out['solar capture price (€/MWh)'] / out['mean price (€/MWh)'] * 100
    out.index.name = 'month'
    return out


def compare_zones(a, b, name_a, name_b) -> pd.Series:
    df = pd.concat([a.rename('a'), b.rename('b')], axis=1, join='inner').dropna()
    return pd.Series({
        f'mean absolute gap {name_a}-{name_b} (€/MWh)': (df.a - df.b).abs().mean(),
        'identical prices (% of time)': np.isclose(df.a, df.b, atol=0.01).mean() * 100,
        'correlation': df.a.corr(df.b),
    })


# ---------------------------------------------------------------- graphiques
def chart_week(prices_utc, gen_wide, tz, start, end, title, path):
    """Prix et production solaire sur une période courte, en deux panneaux, à l'heure locale de la zone."""
    p = prices_utc.tz_convert(tz).loc[start:end]
    s = None
    if gen_wide is not None and 'Solar' in gen_wide.columns:
        s = gen_wide['Solar'].tz_convert(tz).loc[start:end]
    nb = 2 if s is not None else 1
    fig, axes = plt.subplots(nb, 1, figsize=(11, 6.4 if nb == 2 else 3.8), sharex=True, squeeze=False,
                             gridspec_kw={'hspace': 0.12})
    haut = axes[0, 0]
    prix = p.to_numpy()
    haut.plot(p.index, prix, color=BLEU, lw=1.6)
    haut.fill_between(p.index, prix, 0, where=prix < 0, color=BLEU, alpha=0.18, lw=0, interpolate=True)
    haut.axhline(0, color=GRIS, lw=0.8)
    haut.set_ylabel('Day-ahead price (€/MWh)')
    haut.set_title(title)
    if s is not None:
        bas = axes[1, 0]
        bas.fill_between(s.index, 0, s.to_numpy(), color=ORANGE, alpha=0.22, lw=0)
        bas.plot(s.index, s.to_numpy(), color=ORANGE, lw=1.4)
        bas.set_ylabel('Solar generation (MW)')
        bas.set_ylim(bottom=0)
        bas.yaxis.set_major_formatter(mticker.StrMethodFormatter('{x:,.0f}'))
    axe_x = axes[-1, 0]
    axe_x.xaxis.set_major_locator(mdates.DayLocator(tz=tz))
    axe_x.xaxis.set_major_formatter(mdates.DateFormatter('%a %d %b', tz=tz))
    axe_x.set_xlim(p.index[0], p.index[-1])
    fig.savefig(path, bbox_inches='tight')
    plt.close(fig)


def chart_capture(cap, title, path):
    """Prix moyen et prix capté par le solaire, par mois, avec le taux de capture au-dessus de chaque mois."""
    x = np.arange(len(cap))
    largeur = 0.36
    fig, ax = plt.subplots(figsize=(9, 4.4))
    ax.bar(x - largeur / 2 - 0.01, cap['mean price (€/MWh)'], largeur, color=BLEU, label='Mean day-ahead price')
    ax.bar(x + largeur / 2 + 0.01, cap['solar capture price (€/MWh)'], largeur, color=ORANGE,
           label='Solar capture price')
    hauteur = cap[['mean price (€/MWh)', 'solar capture price (€/MWh)']].max(axis=1)
    for i, (h, taux) in enumerate(zip(hauteur, cap['capture rate (%)'])):
        ax.annotate(f'{taux:.0f}%', (x[i], h), xytext=(0, 4), textcoords='offset points',
                    ha='center', va='bottom', fontsize=9, color=ENCRE_2)
    mois = pd.to_datetime(cap.index, format='%Y-%m')
    ax.set_xticks(x, [f'{m:%b %Y}' for m in mois])
    ax.set_ylabel('€/MWh')
    ax.set_ylim(0, hauteur.max() * 1.15)
    ax.set_title(title)
    ax.legend(loc='upper right')
    fig.savefig(path, bbox_inches='tight')
    plt.close(fig)


def chart_battery(res, title, path):
    """Revenu annualisé par MW de chaque scénario de batterie."""
    revenu = res['annualised revenue per MW (k€)'].to_numpy()
    y = np.arange(len(res))[::-1]
    fig, ax = plt.subplots(figsize=(9, 3.6))
    ax.barh(y, revenu, height=0.55, color=VERT)
    for yi, v in zip(y, revenu):
        ax.annotate(f'{v:.1f}', (v, yi), xytext=(4, 0), textcoords='offset points',
                    ha='left', va='center', fontsize=9, color=ENCRE_2)
    ax.set_yticks(y, res['scenario'])
    ax.set_xlabel('Annualised revenue (k€ per MW)')
    ax.set_xlim(0, revenu.max() * 1.12)
    ax.grid(axis='y', visible=False)
    ax.grid(axis='x', visible=True)
    ax.set_title(title)
    fig.savefig(path, bbox_inches='tight')
    plt.close(fig)


def chart_duration(sens, title, path):
    """Revenu annualisé selon la durée de la batterie, par MW de puissance et par MWh de capacité."""
    x = np.arange(len(sens))
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.6), gridspec_kw={'wspace': 0.3})
    for ax, colonne, etiquette in [(axes[0], 'annualised revenue per MW (k€)', 'k€ per MW per year'),
                                   (axes[1], 'annualised revenue per MWh (k€)', 'k€ per MWh per year')]:
        valeurs = sens[colonne].to_numpy()
        ax.bar(x, valeurs, width=0.55, color=VERT)
        for xi, v in zip(x, valeurs):
            ax.annotate(f'{v:.1f}', (xi, v), xytext=(0, 4), textcoords='offset points',
                        ha='center', va='bottom', fontsize=9, color=ENCRE_2)
        ax.set_xticks(x, [f'{d} h' for d in sens['duration (h)']])
        ax.set_ylim(0, valeurs.max() * 1.15)
        ax.set_ylabel(etiquette)
    axes[0].set_title(title)
    fig.savefig(path, bbox_inches='tight')
    plt.close(fig)
