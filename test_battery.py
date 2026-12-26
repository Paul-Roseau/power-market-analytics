"""Tests de l'optimiseur de batterie : comparaison à une recherche exhaustive, contraintes et cas limites"""
import itertools

import numpy as np
import pandas as pd
import pytest

import battery


def recherche_exhaustive(p, niveaux, eta, deg, max_cycles=None):
    """Meilleur profit sur toutes les suites d'actions (-1, 0, +1), batterie vide au début et à la fin, pas de 1 MWh"""
    meilleur = 0.0                                       # ne rien faire est toujours possible
    for actions in itertools.product((-1, 0, 1), repeat=len(p)):
        etat, charges, profit = 0, 0, 0.0
        for prix, action in zip(p, actions):
            etat += action
            if not 0 <= etat <= niveaux:
                break
            if action == 1:
                charges += 1
                profit -= prix
            elif action == -1:
                profit += (prix - deg) * eta
        else:
            if etat == 0 and (max_cycles is None or charges <= niveaux * max_cycles):
                meilleur = max(meilleur, profit)
    return meilleur


def profit_des_actions(p, actions, pas, eta, deg):
    return sum(-x * pas if a == 1 else (x - deg) * eta * pas if a == -1 else 0.0 for x, a in zip(p, actions))


@pytest.mark.parametrize("graine", range(4))
@pytest.mark.parametrize("eta, deg, max_cycles", [(1.0, 0.0, None), (1.0, 0.0, 1), (0.88, 15.0, None),
                                                  (0.88, 15.0, 1)])
def test_optimise_day_matches_exhaustive_search(graine, eta, deg, max_cycles):
    # 8 heures, batterie de 1 MW / 2 MWh : 2 niveaux de charge ; prix négatifs compris
    p = np.random.default_rng(graine).uniform(-50.0, 250.0, 8)
    profit, actions = battery.optimise_day(p, dt=1.0, power_mw=1.0, energy_mwh=2.0, eta=eta, deg=deg,
                                           max_cycles=max_cycles)
    assert profit == pytest.approx(recherche_exhaustive(p, 2, eta, deg, max_cycles))
    assert profit_des_actions(p, actions, 1.0, eta, deg) == pytest.approx(profit)


def test_profit_scales_with_the_energy_per_step():
    # quart d'heure à 2 MW : 0,5 MWh par pas, 1 MWh = 2 niveaux, même optimum que ci-dessus à un facteur 0,5 près
    p = np.random.default_rng(7).uniform(-50.0, 250.0, 8)
    profit, actions = battery.optimise_day(p, dt=0.25, power_mw=2.0, energy_mwh=1.0, eta=0.88, deg=15.0)
    assert profit == pytest.approx(0.5 * recherche_exhaustive(p, 2, 0.88, 15.0))
    assert profit_des_actions(p, actions, 0.5, 0.88, 15.0) == pytest.approx(profit)


def test_actions_respect_state_of_charge_power_and_cycles():
    p = np.random.default_rng(9).uniform(0.0, 200.0, 96)        # un jour au quart d'heure
    _, actions = battery.optimise_day(p, dt=0.25, power_mw=1.0, energy_mwh=2.0, eta=0.88, deg=15.0, max_cycles=2)
    assert set(np.unique(actions)) <= {-1, 0, 1}                 # pleine puissance ou rien, jamais plus de P
    stock = np.cumsum(actions) * 1.0 * 0.25                      # MWh dans la batterie après chaque pas
    assert stock.min() >= 0 and stock.max() <= 2.0
    assert stock[-1] == 0
    assert (actions == 1).sum() * 0.25 <= 2 * 2.0                # au plus deux charges complètes
    profit_1, _ = battery.optimise_day(p, 0.25, 1.0, 2.0, 0.88, 15.0, max_cycles=1)
    profit_2, _ = battery.optimise_day(p, 0.25, 1.0, 2.0, 0.88, 15.0, max_cycles=2)
    assert profit_2 >= profit_1


@pytest.mark.parametrize("eta, deg", [(1.0, 0.0), (0.88, 15.0)])
def test_flat_prices_give_no_profit(eta, deg):
    profit, actions = battery.optimise_day(np.full(24, 80.0), dt=1.0, power_mw=1.0, energy_mwh=2.0, eta=eta, deg=deg)
    assert profit == pytest.approx(0.0)
    assert not actions.any()


def test_version_1_is_an_upper_bound_without_losses_and_one_cycle():
    # la version 1 ignore l'ordre chronologique : sans pertes et à un cycle par jour, elle majore l'optimum
    index = pd.date_range("2026-03-02", periods=96 * 5, freq="15min", tz="UTC")
    prix = pd.Series(np.random.default_rng(12).uniform(-20.0, 220.0, len(index)), index=index)
    v1 = battery.naive_v1(prix, "Europe/Warsaw")
    chrono = battery.optimise(prix, "Europe/Warsaw", eta=1.0, deg=0.0, max_cycles=1)["profit"]
    assert v1.index.equals(chrono.index) and len(v1) == 5
    assert (chrono <= v1 + 1e-9).all()
    assert (chrono < v1 - 1.0).any()
