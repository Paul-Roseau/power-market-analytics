"""Tests des indicateurs de marché : taux de capture solaire recalculé à la main"""
import numpy as np
import pandas as pd
import pytest

import analytics

TZ = "Europe/Warsaw"


def deux_jours():
    """10 et 11 juin 2026, heure de Varsovie : prix au quart d'heure, production à l'heure comme dans certains exports.
    100 €/MWh hors soleil ; de 11 h à 15 h, 40 €/MWh et 10 MW de solaire le 10, 20 €/MWh et 30 MW le 11. Les prix
    alternent à ±10 €/MWh d'un quart d'heure à l'autre : seul le passage à la moyenne horaire donne le bon résultat"""
    quarts = pd.date_range("2026-06-10", "2026-06-12", freq="15min", inclusive="left", tz=TZ)
    heures = pd.date_range("2026-06-10", "2026-06-12", freq="h", inclusive="left", tz=TZ)

    def journee(index, le_10, le_11, sinon):
        soleil = (index.hour >= 11) & (index.hour < 15)
        return np.where(soleil, np.where(index.day == 10, le_10, le_11), sinon)

    alterne = np.where(np.arange(len(quarts)) % 2 == 0, -10.0, 10.0)
    prix = pd.Series(journee(quarts, 40.0, 20.0, 100.0) + alterne, index=quarts.tz_convert("UTC"))
    production = pd.DataFrame({'Solar': journee(heures, 10.0, 30.0, 0.0), 'Wind Onshore': 500.0},
                              index=heures.tz_convert("UTC"))
    return prix, production


def test_solar_capture_rate_matches_a_hand_calculation():
    prix, production = deux_jours()
    capture = analytics.solar_capture(prix, production, TZ)
    assert list(capture.index) == ["2026-06"]
    ligne = capture.loc["2026-06"]
    # moyenne des 48 prix horaires : (40 h à 100 + 4 h à 40 + 4 h à 20) / 48 = 88,33 €/MWh
    # prix capté : (4 h x 10 MW x 40 + 4 h x 30 MW x 20) / (4 h x 10 MW + 4 h x 30 MW) = 25 €/MWh
    assert ligne["mean price (€/MWh)"] == pytest.approx(4240 / 48)
    assert ligne["solar capture price (€/MWh)"] == pytest.approx(25.0)
    assert ligne["capture rate (%)"] == pytest.approx(25.0 / (4240 / 48) * 100)   # 28,3 %


def test_solar_capture_without_solar_column_is_empty():
    prix, production = deux_jours()
    assert analytics.solar_capture(prix, production.drop(columns='Solar'), TZ).empty
    assert analytics.solar_capture(prix, None, TZ).empty
