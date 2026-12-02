"""Arbitrage d'une batterie sur les prix day-ahead.

Deux modèles :
- naive_v1 : la version 1 de v1/Battery_Arbitrage_Strategy.py (les n quarts d'heure les moins chers achetés,
  les n plus chers vendus, sans ordre ni pertes) ;
- optimise : programmation dynamique exacte, jour par jour, qui respecte l'ordre chronologique,
  l'état de charge, le rendement et le coût de dégradation. Aucune dépendance à un solveur.

Les deux supposent une connaissance parfaite des prix day-ahead : ce sont des plafonds théoriques.
"""
import numpy as np
import pandas as pd


def step_hours(index) -> float:
    """Durée d'un pas de temps en heures (0,25 pour le quart d'heure, 1 pour l'heure)."""
    return float(pd.Series(index).diff().dropna().dt.total_seconds().median() / 3600)


def _days(prices_utc, tz):
    loc = prices_utc.tz_convert(tz)
    dt = step_hours(loc.index)
    for day, g in loc.groupby(loc.index.date):
        if len(g) >= 0.9 * 24 / dt:  # on écarte les journées trop incomplètes
            yield day, g.to_numpy(dtype=float), dt


def naive_v1(prices_utc, tz, power_mw=1.0, energy_mwh=2.0) -> pd.Series:
    """Reproduit la version 1, généralisée à n'importe quel pas de temps."""
    out = {}
    for day, p, dt in _days(prices_utc, tz):
        n = int(round(energy_mwh / (power_mw * dt)))
        s = np.sort(p)
        out[day] = (s[-n:].sum() - s[:n].sum()) * power_mw * dt
    return pd.Series(out, name='profit')


def optimise_day(p, dt, power_mw, energy_mwh, eta, deg, max_cycles=None):
    """Optimum exact d'une journée. Retourne (profit, actions) avec action +1 = charge, -1 = décharge.

    Hypothèses : on charge ou décharge à pleine puissance par pas, la batterie part vide et finit vide,
    le rendement aller-retour est appliqué à la décharge, la dégradation est payée par MWh restitué.
    max_cycles limite l'énergie chargée dans la journée (None : pas de limite).
    """
    step = power_mw * dt                      # MWh stockés ou déstockés par pas
    n = int(round(energy_mwh / step))         # nombre de niveaux de charge
    C = n * max_cycles if max_cycles else 0   # nombre maximal de pas de charge dans la journée
    T = len(p)
    NEG = -1e18
    V = np.full((n + 1, C + 1), NEG)
    V[0, 0] = 0.0
    choice = np.zeros((T, n + 1, C + 1), dtype=np.int8)
    for t in range(T):
        charge = np.full_like(V, NEG)
        if max_cycles:
            charge[1:, 1:] = V[:-1, :-1] - p[t] * step            # acheter step MWh (consomme du quota)
        else:
            charge[1:, :] = V[:-1, :] - p[t] * step
        dis = np.full_like(V, NEG)
        dis[:-1, :] = V[1:, :] + (p[t] - deg) * eta * step        # revendre step × η MWh
        stack = np.stack([V, charge, dis])
        best = stack.argmax(axis=0)
        V = np.take_along_axis(stack, best[None], axis=0)[0]
        choice[t] = best
    c = int(V[0].argmax())
    profit = float(V[0, c])
    actions = np.zeros(T, dtype=np.int8)
    s = 0
    for t in range(T - 1, -1, -1):            # on remonte le chemin optimal
        b = choice[t, s, c]
        if b == 1:
            actions[t] = 1
            s -= 1
            if max_cycles:
                c -= 1
        elif b == 2:
            actions[t] = -1
            s += 1
    return profit, actions


def optimise(prices_utc, tz, power_mw=1.0, energy_mwh=2.0, eta=0.88, deg=15.0, max_cycles=None) -> pd.DataFrame:
    """Profit et nombre de cycles par jour."""
    rows = {}
    for day, p, dt in _days(prices_utc, tz):
        profit, act = optimise_day(p, dt, power_mw, energy_mwh, eta, deg, max_cycles)
        cycles = (act == -1).sum() * power_mw * dt / energy_mwh
        rows[day] = (profit, cycles)
    return pd.DataFrame.from_dict(rows, orient='index', columns=['profit', 'cycles'])


def compare(prices_utc, tz, power_mw=1.0, energy_mwh=2.0, eta=0.88, deg=15.0):
    """Décompose l'écart entre la version 1 et des modèles de plus en plus réalistes."""
    v1 = naive_v1(prices_utc, tz, power_mw, energy_mwh)
    a = optimise(prices_utc, tz, power_mw, energy_mwh, eta=1.0, deg=0.0, max_cycles=1)
    b = optimise(prices_utc, tz, power_mw, energy_mwh, eta=eta, deg=deg, max_cycles=1)
    c = optimise(prices_utc, tz, power_mw, energy_mwh, eta=eta, deg=deg, max_cycles=2)
    days = len(v1)
    res = pd.DataFrame({
        'scenario': ['1. Version 1: no order, no losses',
                     '2. Chronological order, 1 cycle a day',
                     '3. + %.0f%% efficiency, %.0f €/MWh degradation' % (eta * 100, deg),
                     '4. + up to 2 cycles a day'],
        'total revenue (€)': [v1.sum(), a['profit'].sum(), b['profit'].sum(), c['profit'].sum()],
        'cycles per day': [1.0, a['cycles'].mean(), b['cycles'].mean(), c['cycles'].mean()],
    })
    res['annualised revenue per MW (k€)'] = res['total revenue (€)'] / days * 365 / power_mw / 1000
    res['vs version 1 (%)'] = (res['total revenue (€)'] / v1.sum() - 1) * 100
    return res, days


def duration_sensitivity(prices_utc, tz, power_mw=1.0, durations=(1, 2, 4), eta=0.88, deg=15.0, max_cycles=2):
    """Revenu selon la durée de la batterie (énergie = puissance x durée), avec le modèle complet du scénario 4."""
    lignes = []
    for h in durations:
        r = optimise(prices_utc, tz, power_mw, power_mw * h, eta=eta, deg=deg, max_cycles=max_cycles)
        par_an = r['profit'].sum() / len(r) * 365
        lignes.append({
            'duration (h)': f'{h:g}',
            'energy (MWh)': power_mw * h,
            'cycles per day': r['cycles'].mean(),
            'annualised revenue per MW (k€)': par_an / power_mw / 1000,
            'annualised revenue per MWh (k€)': par_an / (power_mw * h) / 1000,
        })
    return pd.DataFrame(lignes)
