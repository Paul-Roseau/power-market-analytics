import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

file_prices = "GUI_ENERGY_PRICES_202512312300-202612312300.csv"
file_gen = "AGGREGATED_GENERATION_PER_TYPE_GENERATION_202512312300-202612312300.csv"

print(" Chargement et nettoyage des données...")

try:
    # 1. PRIX
    df_prices = pd.read_csv(file_prices)
    df_prices['Start_Time'] = df_prices['MTU (CET/CEST)'].str.split(' - ').str[0]
    df_prices['Start_Time'] = df_prices['Start_Time'].str.replace(' \(CET\)', '', regex=True).str.replace(' \(CEST\)', '', regex=True)
    df_prices['Start_Time'] = pd.to_datetime(df_prices['Start_Time'], format='%d/%m/%Y %H:%M:%S')
    df_prices.set_index('Start_Time', inplace=True)
    price_col = 'Day-ahead Price (EUR/MWh)'
    df_prices[price_col] = pd.to_numeric(df_prices[price_col], errors='coerce')
    df_prices = df_prices[[price_col]].dropna()

    # 2. SOLAIRE
    df_gen = pd.read_csv(file_gen)
    df_solar = df_gen[df_gen['Production Type'] == 'Solar'].copy()
    df_solar['Start_Time'] = df_solar['MTU (CET/CEST)'].str.split(' - ').str[0]
    df_solar['Start_Time'] = df_solar['Start_Time'].str.replace(' \(CET\)', '', regex=True).str.replace(' \(CEST\)', '', regex=True)
    df_solar['Start_Time'] = pd.to_datetime(df_solar['Start_Time'], format='%d/%m/%Y %H:%M:%S', errors='coerce')
    df_solar.set_index('Start_Time', inplace=True)
    solar_col = 'Generation (MW)'
    df_solar[solar_col] = pd.to_numeric(df_solar[solar_col].replace('-', ''), errors='coerce').fillna(0)
    df_solar = df_solar[[solar_col]]

    # 3. MERGE
    df_final = pd.merge(df_prices, df_solar, left_index=True, right_index=True, how='inner')

    # 4. GRAPHIQUE SUR UNE SEMAINE COMPLÈTE
    print(" Génération du graphique...")
    
    # Variable : du lundi 1 fevrier au dimanche 31 mai à 23h59
    df_zoom = df_final.loc['2026-05-09':'2026-05-12']
    
    fig, ax1 = plt.subplots(figsize=(16, 7))

    # Courbe des prix
    ax1.set_ylabel('Prix Spot (€/MWh)', color='#1f77b4', fontweight='bold', fontsize=12)
    ax1.plot(df_zoom.index, df_zoom[price_col], color='#1f77b4', linewidth=2, label='Prix')
    ax1.tick_params(axis='y', labelcolor='#1f77b4')
    ax1.axhline(0, color='red', linestyle='--', linewidth=1.5) 

    # Courbe de production
    ax2 = ax1.twinx() 
    ax2.set_ylabel('Production Solaire (MW)', color='#ffbc00', fontweight='bold', fontsize=12)
    ax2.fill_between(df_zoom.index, 0, df_zoom[solar_col], color='#ffbc00', alpha=0.3)
    ax2.plot(df_zoom.index, df_zoom[solar_col], color='#ffbc00', linewidth=1.5)
    ax2.tick_params(axis='y', labelcolor='#e6a800')

    # Formatage de l'axe X pour bien lire les jours de la semaine
    ax1.xaxis.set_major_formatter(mdates.DateFormatter('%A %d %b'))
    plt.xticks(rotation=45)

    plt.title("Dynamique Hebdomadaire : Impact du Solaire sur les Prix en Pologne (Mai 2026)", fontsize=14, fontweight='bold')
    fig.tight_layout()
    plt.grid(True, alpha=0.3)
    plt.show()

except Exception as e:
    print(f" Erreur : {e}")