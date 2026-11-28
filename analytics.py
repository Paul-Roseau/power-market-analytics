"""Indicateurs de marché : prix négatifs et nuls, spreads, prix capté par le solaire, comparaison de zones."""
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def price_stats(prices_utc, tz) -> pd.Series:
    loc = prices_utc.tz_convert(tz)
    d = loc.groupby(loc.index.date).agg(['min', 'max'])
    return pd.Series({
        'prix moyen (€/MWh)': loc.mean(),
        'part des prix négatifs (%)': (loc < 0).mean() * 100,
        'part des prix nuls (%)': (loc.abs() < 0.005).mean() * 100,
        'prix minimum (€/MWh)': loc.min(),
        'prix maximum (€/MWh)': loc.max(),
        'spread journalier moyen (€/MWh)': (d['max'] - d['min']).mean(),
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
        'prix moyen (€/MWh)': g['price'].mean(),
        'prix capté solaire (€/MWh)': (g['price'] * g['solar']).sum() / g['solar'].sum(),
    }))
    out['taux de capture (%)'] = out['prix capté solaire (€/MWh)'] / out['prix moyen (€/MWh)'] * 100
    return out


def compare_zones(a, b, name_a, name_b) -> pd.Series:
    df = pd.concat([a.rename('a'), b.rename('b')], axis=1, join='inner').dropna()
    return pd.Series({
        f'écart moyen absolu {name_a}-{name_b} (€/MWh)': (df.a - df.b).abs().mean(),
        'part du temps à prix identiques (%)': np.isclose(df.a, df.b, atol=0.01).mean() * 100,
        'corrélation': df.a.corr(df.b),
    })


def chart_week(prices_utc, gen_wide, tz, start, end, title, path):
    """Prix et production solaire sur une période courte (graphique de la version 1, enregistré en PNG)."""
    p = prices_utc.tz_convert(tz).loc[start:end]
    fig, ax1 = plt.subplots(figsize=(14, 6))
    ax1.plot(p.index, p.values, color='#1f77b4', lw=2)
    ax1.axhline(0, color='red', ls='--', lw=1.2)
    ax1.set_ylabel('Prix day-ahead (€/MWh)', color='#1f77b4')
    if gen_wide is not None and 'Solar' in gen_wide.columns:
        s = gen_wide['Solar'].tz_convert(tz).loc[start:end]
        ax2 = ax1.twinx()
        ax2.fill_between(s.index, 0, s.values, color='#ffbc00', alpha=0.3)
        ax2.set_ylabel('Production solaire (MW)', color='#c98f00')
    ax1.set_title(title)
    ax1.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)
