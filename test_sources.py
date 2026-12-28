"""Tests de la lecture des exports CSV ENTSO-E : changements d'heure, pas du quart d'heure, séquences et filières"""
import numpy as np
import pandas as pd
import pytest

import sources

TZ = "Europe/Brussels"                          # en-tête « MTU (CET/CEST) » de l'export
PAS = pd.Timedelta("15min")
EN_TETE_PRIX = ['MTU (CET/CEST)', 'Area', 'Sequence', 'Day-ahead Price (EUR/MWh)', 'Intraday Period (CET/CEST)',
                'Intraday Price (EUR/MWh)']


def horodatage(t, annoter):
    """Heure locale d'un instant UTC au format de la plateforme ; comme dans l'export de mars 2026, les heures voisines
    d'un changement d'heure portent (CET) ou (CEST)"""
    local = t.tz_convert(TZ)
    texte = f"{local:%d/%m/%Y %H:%M:%S}"
    voisine = any((t + d).tz_convert(TZ).utcoffset() != local.utcoffset() for d in (-PAS, PAS))
    if annoter and voisine:
        texte += " (CEST)" if local.dst() else " (CET)"
    return texte


def colonne_mtu(debut_utc, fin_utc, annoter=True):
    utc = pd.date_range(debut_utc, fin_utc, freq="15min", inclusive="left", tz="UTC")
    return utc, [f"{horodatage(t, annoter)} - {horodatage(t + PAS, annoter)}" for t in utc]


def ecrire_prix(chemin, mtu, prix, sequences=None):
    lignes = pd.DataFrame({EN_TETE_PRIX[0]: mtu, 'Area': 'BZN|PL',
                           'Sequence': sequences if sequences is not None else 'Without Sequence',
                           EN_TETE_PRIX[3]: prix, EN_TETE_PRIX[4]: '', EN_TETE_PRIX[5]: ''})
    lignes.to_csv(chemin, index=False)
    return chemin


@pytest.mark.parametrize("annoter", [True, False])
@pytest.mark.parametrize("debut, fin, nb", [("2026-03-28 23:00", "2026-03-29 22:00", 92),     # journée de 23 h
                                            ("2026-10-24 22:00", "2026-10-25 23:00", 100)])  # journée de 25 h
def test_clock_change_days_are_read_in_order_in_utc(tmp_path, annoter, debut, fin, nb):
    utc, mtu = colonne_mtu(debut, fin, annoter)
    assert len(mtu) == nb
    prix = sources.read_prices_csv(ecrire_prix(tmp_path / "prix.csv", mtu, np.arange(nb, dtype=float)))
    assert prix.index.equals(utc)                               # chaque quart d'heure une fois, en UTC
    assert prix.to_numpy() == pytest.approx(np.arange(nb))       # dans l'ordre du fichier
    assert set(prix.index.tz_convert(TZ).date) == {utc[0].tz_convert(TZ).date()}


def test_platform_labels_around_the_spring_clock_change(tmp_path):
    # libellés relevés dans l'export polonais du 29 mars 2026 : 01:45 (CET) est suivi de 03:00 (CEST)
    mtu = ["29/03/2026 01:30:00 - 29/03/2026 01:45:00 (CET)",
           "29/03/2026 01:45:00 (CET) - 29/03/2026 03:00:00 (CEST)",
           "29/03/2026 03:00:00 (CEST) - 29/03/2026 03:15:00"]
    prix = sources.read_prices_csv(ecrire_prix(tmp_path / "prix.csv", mtu, [1.0, 2.0, 3.0]))
    assert list(prix.index) == list(pd.date_range("2026-03-29 00:30", periods=3, freq="15min", tz="UTC"))


@pytest.mark.parametrize("autre, gardee", [("Sequence 2", "Sequence 1"),            # sinon la première du fichier
                                           ("Without Sequence", "Without Sequence")])  # séquence unique si présente
def test_one_sequence_is_kept_and_missing_prices_are_dropped(tmp_path, autre, gardee):
    utc, mtu = colonne_mtu("2026-01-05 00:00", "2026-01-05 01:00")
    lignes = {"Sequence 1": ["99"] * 4, autre: ["99"] * 4}
    lignes[gardee] = ["50.5", "n/e", "52", "53"]
    chemin = ecrire_prix(tmp_path / "prix.csv", mtu * 2, lignes["Sequence 1"] + lignes[autre],
                         sequences=["Sequence 1"] * 4 + [autre] * 4)
    prix = sources.read_prices_csv(chemin)
    assert prix.index.equals(utc.delete(1))
    assert prix.to_numpy() == pytest.approx([50.5, 52.0, 53.0])


def test_generation_is_pivoted_by_type_with_missing_values(tmp_path):
    utc, mtu = colonne_mtu("2026-06-01 10:00", "2026-06-01 10:30")
    lignes = pd.DataFrame({'MTU (CET/CEST)': mtu * 2, 'Area': 'BZN|PL',
                           'Production Type': ['Solar'] * 2 + ['Wind Onshore'] * 2,
                           'Generation (MW)': ['1200.5', 'n/e', '-', '800']})
    lignes.to_csv(tmp_path / "production.csv", index=False)
    production = sources.read_generation_csv(tmp_path / "production.csv")
    assert list(production.columns) == ['Solar', 'Wind Onshore']
    assert production.index.equals(utc)
    assert production.loc[utc[0], 'Solar'] == pytest.approx(1200.5)
    assert production.loc[utc[1], 'Wind Onshore'] == pytest.approx(800.0)
    assert np.isnan(production.loc[utc[1], 'Solar']) and np.isnan(production.loc[utc[0], 'Wind Onshore'])
