import pandas as pd
import matplotlib.pyplot as plt

file_prices = "GUI_ENERGY_PRICES_202512312300-202612312300.csv"

print("Initialisation de l'algorithme d'Arbitrage de Batterie...")

try:
    df = pd.read_csv(file_prices)
    df['Start_Time'] = df['MTU (CET/CEST)'].str.split(' - ').str[0]
    
    # Ajout des 'r' pour éviter le SyntaxWarning
    df['Start_Time'] = df['Start_Time'].str.replace(r' \(CET\)', '', regex=True).str.replace(r' \(CEST\)', '', regex=True)
    df['Start_Time'] = pd.to_datetime(df['Start_Time'], format='%d/%m/%Y %H:%M:%S')
    df.set_index('Start_Time', inplace=True)
    
    price_col = 'Day-ahead Price (EUR/MWh)'
    df[price_col] = pd.to_numeric(df[price_col], errors='coerce')
    
    # CORRECTION ICI : On drop uniquement si le prix est manquant
    df = df.dropna(subset=[price_col])

    # 2. PARAMÈTRES DE L'ACTIF (La Batterie)
    
    puissance_mw = 1   
    blocs_15m_charge = 8      
    blocs_15m_decharge = 8    

    
    # 3. MOTEUR D'OPTIMISATION FINANCIÈRE
  
    daily_profits = []

    for date, group in df.groupby(df.index.date):
        # CORRECTION ICI : Une journée complète par 15 min fait 96 blocs
        # On accepte 90 blocs minimum au cas où il manque quelques données
        if len(group) < 90: 
            continue
            
        sorted_prices = group[price_col].sort_values()
        
        # Le prix est en MWh. Pour des blocs de 15 min, on divise par 4
        # On charge (achète) pendant les heures les moins chères
        cost = (sorted_prices.head(blocs_15m_charge).sum() / 4) * puissance_mw
        
        # On décharge (vend) pendant les heures les plus chères
        revenue = (sorted_prices.tail(blocs_15m_decharge).sum() / 4) * puissance_mw
        
        profit = revenue - cost
        daily_profits.append({'Date': pd.to_datetime(date), 'Profit_EUR': profit})

    df_profit = pd.DataFrame(daily_profits).set_index('Date')

    # 4. RÉSULTATS et VISUALISATION
    total_profit = df_profit['Profit_EUR'].sum()
    print(f"\n Simulation terminée sur {len(df_profit)} jours.")
    print(f" Revenu brut annuel généré par la batterie de 1 MW : {total_profit:,.2f} €")

    df_profit['Cumulative_Profit'] = df_profit['Profit_EUR'].cumsum()
    
    plt.figure(figsize=(12, 6))
    plt.plot(df_profit.index, df_profit['Cumulative_Profit'], color='#2ca02c', linewidth=2)
    plt.fill_between(df_profit.index, 0, df_profit['Cumulative_Profit'], color='#2ca02c', alpha=0.1)
    
    plt.title("Stratégie d'Arbitrage : Revenus Cumulés d'une Batterie de 1 MW (Pologne 2026)")
    plt.ylabel("Profit Cumulé (€)")
    plt.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.show()

except Exception as e:
    print(f" Erreur : {e}")