"""Chargement des données ENTSO-E : API (entsoe-py) ou exports CSV de la plateforme de transparence.

Toutes les séries sont renvoyées avec un index en UTC : on ne convertit en heure locale
qu'au moment de regrouper par jour ou par mois. Cela règle le problème des changements d'heure.
"""
import os
import pandas as pd

# Fuseau local de chaque zone (pour découper les journées)
ZONES = {
    'ES': 'Europe/Madrid', 'PT': 'Europe/Madrid', 'FR': 'Europe/Paris',  # journée de marché ibérique en heure d'Espagne
    'PL': 'Europe/Warsaw', 'DE_LU': 'Europe/Berlin', 'IT_NORD': 'Europe/Rome',
}
# Fuseau d'affichage choisi dans l'export CSV (indiqué dans l'en-tête de la colonne MTU)
HEADER_TZ = {'CET/CEST': 'Europe/Brussels', 'WET/WEST': 'Europe/Lisbon',
             'EET/EEST': 'Europe/Athens', 'UTC': 'UTC'}
_FLAG = r'\s*\((CET|CEST|WET|WEST|EET|EEST)\)'
_DST = {'CEST', 'WEST', 'EEST'}


# ---------------------------------------------------------------- CSV
def _mtu_to_utc(col: pd.Series, header: str) -> pd.DatetimeIndex:
    """Transforme « 01/01/2026 00:00:00 - 01/01/2026 00:15:00 » en début de période, en UTC."""
    tz = next((v for k, v in HEADER_TZ.items() if k in header), 'Europe/Brussels')
    start = col.astype(str).str.split(' - ').str[0]
    flag = start.str.extract(_FLAG)[0]
    naive = pd.DatetimeIndex(pd.to_datetime(start.str.replace(_FLAG, '', regex=True),
                                            format='%d/%m/%Y %H:%M:%S'))
    if tz == 'UTC':
        return naive.tz_localize('UTC')
    dst = flag.isin(_DST).to_numpy()
    idx = naive.tz_localize(tz, ambiguous=dst, nonexistent='shift_forward')
    if idx.has_duplicates:  # heure répétée d'octobre sans annotation : on laisse pandas déduire
        idx = naive.tz_localize(tz, ambiguous='infer', nonexistent='shift_forward')
    return idx.tz_convert('UTC')


def read_prices_csv(path: str) -> pd.Series:
    """Prix day-ahead d'un export « Energy Prices » de la plateforme ENTSO-E."""
    df = pd.read_csv(path)
    tcol = next(c for c in df.columns if c.startswith('MTU'))
    if 'Sequence' in df.columns and df['Sequence'].nunique() > 1:
        keep = 'Without Sequence' if 'Without Sequence' in set(df['Sequence']) else df['Sequence'].iloc[0]
        df = df[df['Sequence'] == keep]
    pcol = next(c for c in df.columns if c.startswith('Day-ahead Price'))
    s = pd.Series(pd.to_numeric(df[pcol], errors='coerce').to_numpy(),
                  index=_mtu_to_utc(df[tcol], tcol), name='price')
    return s.dropna().sort_index()


def read_generation_csv(path: str) -> pd.DataFrame:
    """Production par filière d'un export « Aggregated Generation per Type » ; une colonne par filière (MW)."""
    df = pd.read_csv(path)
    tcol = next(c for c in df.columns if c.startswith('MTU'))
    gcol = next(c for c in df.columns if c.startswith('Generation'))
    df['utc'] = _mtu_to_utc(df[tcol], tcol)
    df[gcol] = pd.to_numeric(df[gcol], errors='coerce')  # « n/e » et « - » deviennent vides
    wide = df.pivot_table(index='utc', columns='Production Type', values=gcol, aggfunc='mean')
    return wide.sort_index()


# ---------------------------------------------------------------- API
def _key_from_file():
    """Lit la clé dans cle_api.txt, à côté des scripts (fichier exclu du dépôt par .gitignore)."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cle_api.txt')
    if os.path.exists(path):
        with open(path, encoding='utf-8') as f:
            key = f.read().strip()
        return key or None
    return None


def _client(api_key=None):
    try:
        from entsoe import EntsoePandasClient
    except ImportError as e:
        raise ImportError("entsoe-py est nécessaire pour l'API : pip install entsoe-py") from e
    key = api_key or os.environ.get('ENTSOE_API_KEY') or _key_from_file()
    if not key:
        raise RuntimeError("Clé API absente : fichier cle_api.txt ou variable d'environnement ENTSOE_API_KEY.")
    return EntsoePandasClient(api_key=key)


def _chunks(start, end):
    """Découpe la période en mois pour ménager l'API."""
    edges = list(pd.date_range(start, end, freq='MS'))
    if not edges or edges[0] > start:
        edges = [start] + edges
    if edges[-1] < end:
        edges.append(end)
    return list(zip(edges[:-1], edges[1:]))


def _cache_path(cache_dir, zone, kind, s, e):
    os.makedirs(cache_dir, exist_ok=True)
    return os.path.join(cache_dir, f'{zone}_{kind}_{s:%Y%m%d}_{e:%Y%m%d}.csv')


def fetch_prices(zone, start, end, api_key=None, cache_dir='data') -> pd.Series:
    """Prix day-ahead via l'API ENTSO-E, avec cache local pour ne pas rappeler l'API."""
    tz = ZONES.get(zone, 'Europe/Brussels')
    s, e = pd.Timestamp(start, tz=tz), pd.Timestamp(end, tz=tz)
    cache = _cache_path(cache_dir, zone, 'prix', s, e)
    if os.path.exists(cache):
        c = pd.read_csv(cache, index_col=0)
        c.index = pd.to_datetime(c.index, utc=True)
        return c.iloc[:, 0].rename('price')
    client = _client(api_key)
    parts = []
    for a, b in _chunks(s, e):
        try:
            parts.append(client.query_day_ahead_prices(zone, start=a, end=b))
        except Exception as err:  # mois sans données publiées : on continue
            print(f'  {zone} {a:%Y-%m} : pas de prix ({type(err).__name__})')
    if not parts:
        raise RuntimeError(f'Aucun prix reçu pour {zone} : dates ou clé API à vérifier.')
    ser = pd.concat(parts).sort_index()
    ser = ser[~ser.index.duplicated(keep='first')].tz_convert('UTC').rename('price')
    ser.to_csv(cache)
    return ser


def fetch_generation(zone, start, end, api_key=None, cache_dir='data') -> pd.DataFrame:
    """Production par filière via l'API ENTSO-E, avec cache local."""
    tz = ZONES.get(zone, 'Europe/Brussels')
    s, e = pd.Timestamp(start, tz=tz), pd.Timestamp(end, tz=tz)
    cache = _cache_path(cache_dir, zone, 'production', s, e)
    if os.path.exists(cache):
        c = pd.read_csv(cache, index_col=0)
        c.index = pd.to_datetime(c.index, utc=True)
        return c
    client = _client(api_key)
    parts = []
    for a, b in _chunks(s, e):
        try:
            df = client.query_generation(zone, start=a, end=b, psr_type=None)
        except Exception as err:
            print(f'  {zone} {a:%Y-%m} : pas de production ({type(err).__name__})')
            continue
        if isinstance(df.columns, pd.MultiIndex):  # certaines zones séparent production et consommation
            lvl = df.columns.get_level_values(1)
            df = df.xs('Actual Aggregated', axis=1, level=1) if 'Actual Aggregated' in set(lvl) else df.droplevel(1, axis=1)
        parts.append(df)
    if not parts:
        raise RuntimeError(f'Aucune production reçue pour {zone}.')
    wide = pd.concat(parts).sort_index()
    wide = wide[~wide.index.duplicated(keep='first')].tz_convert('UTC')
    wide.to_csv(cache)
    return wide
