"""Analyse de marché et arbitrage batterie, zone par zone.

Exemples :
  # Exports CSV de la plateforme de transparence ENTSO-E, rangés dans data/
  python run_analysis.py --csv PL data/prix.csv data/production.csv --semaine 2026-05-09 2026-05-12

  # Espagne et Portugal via l'API ENTSO-E (clé dans la variable ENTSOE_API_KEY ou dans cle_api.txt)
  python run_analysis.py --zones ES PT --start 2026-01-01 --end 2026-09-01
"""
import argparse
import os
import pandas as pd

import sources
import battery
import analytics

pd.set_option('display.width', 160)
pd.set_option('display.max_columns', 10)
pd.set_option('display.float_format', lambda x: f'{x:,.1f}'.replace(',', ' '))


def load(args):
    data = {}
    for spec in args.csv or []:
        if len(spec) < 2:
            raise SystemExit('Format attendu : --csv ZONE fichier_prix.csv [fichier_production.csv]')
        zone, prix = spec[0], spec[1]
        gen = spec[2] if len(spec) > 2 else None
        for f in [prix, gen]:
            if f and not os.path.exists(f):
                raise SystemExit(f'Fichier introuvable : {f}')
        data[zone] = (sources.read_prices_csv(prix), sources.read_generation_csv(gen) if gen else None)
    for zone in args.zones or []:
        try:
            p = sources.fetch_prices(zone, args.start, args.end)
        except (RuntimeError, ImportError) as e:
            raise SystemExit(f'Impossible de télécharger {zone} : {e}')
        try:
            g = sources.fetch_generation(zone, args.start, args.end)
        except Exception as e:  # la production est un bonus : on continue sans
            print(f'  Production indisponible pour {zone} : {e}')
            g = None
        data[zone] = (p, g)
    return data


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--zones', nargs='*', help='Zones à télécharger via l\'API : ES PT FR DE_LU...')
    ap.add_argument('--start', default='2026-01-01')
    ap.add_argument('--end', default='2026-09-01')
    ap.add_argument('--csv', action='append', nargs='+', metavar='ARG', help='ZONE fichier_prix.csv [fichier_production.csv]')
    ap.add_argument('--puissance', type=float, default=1.0, help='MW')
    ap.add_argument('--energie', type=float, default=2.0, help='MWh')
    ap.add_argument('--rendement', type=float, default=0.88)
    ap.add_argument('--usure', type=float, default=15.0, help='€ par MWh restitué')
    ap.add_argument('--semaine', nargs=2, metavar=('DEBUT', 'FIN'), help='Période du graphique prix/solaire')
    ap.add_argument('--sortie', default='output')
    args = ap.parse_args()
    os.makedirs(args.sortie, exist_ok=True)

    data = load(args)
    for zone, (p, g) in data.items():
        tz = sources.ZONES.get(zone, 'Europe/Brussels')
        debut, fin = p.index.min().tz_convert(tz), p.index.max().tz_convert(tz)   # dates en heure locale
        print(f'\n===== {zone} : {debut:%d/%m/%Y} au {fin:%d/%m/%Y}, pas de {battery.step_hours(p.index) * 60:.0f} min =====')
        st = analytics.price_stats(p, tz)
        print(st.to_string())
        res, days = battery.compare(p, tz, args.puissance, args.energie, args.rendement, args.usure)
        print(f'\nBatterie {args.puissance:g} MW / {args.energie:g} MWh sur {days} jours (plafond théorique, prix connus à l\'avance) :')
        print(res.to_string(index=False))
        cap = analytics.solar_capture(p, g, tz)
        if len(cap):
            print('\nSolaire, par mois :')
            print(cap.to_string())
            cap.to_csv(os.path.join(args.sortie, f'{zone}_capture_solaire.csv'))
        st.to_csv(os.path.join(args.sortie, f'{zone}_indicateurs.csv'))
        res.to_csv(os.path.join(args.sortie, f'{zone}_batterie.csv'), index=False)
        if args.semaine:
            path = os.path.join(args.sortie, f'{zone}_prix_solaire.png')
            analytics.chart_week(p, g, tz, args.semaine[0], args.semaine[1],
                                 f'Prix day-ahead et production solaire, {zone}', path)
            print(f'\nGraphique : {path}')
    if 'ES' in data and 'PT' in data:
        print('\n===== Espagne et Portugal =====')
        print(analytics.compare_zones(data['ES'][0], data['PT'][0], 'ES', 'PT').to_string())


if __name__ == '__main__':
    main()
