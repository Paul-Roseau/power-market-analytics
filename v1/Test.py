import pandas as pd 

# 1. On charge le fichier
mon_tableau = pd.read_csv("GUI_ENERGY_PRICES_202512312300-202612312300.csv")

# 2. On crée la colonne 'Start_Time' en coupant le texte au niveau du tiret ' - '
mon_tableau['Start_Time'] = mon_tableau['MTU (CET/CEST)'].str.split(' - ').str[0]

# 3. On enlève les résidus de texte (CET) ou (CEST)
mon_tableau['Start_Time'] = mon_tableau['Start_Time'].str.replace(r' \(CET\)', '', regex=True).str.replace(r' \(CEST\)', '', regex=True)

# 4. On la convertit en vraie date
mon_tableau['Start_Time'] = pd.to_datetime(mon_tableau['Start_Time'], format='%d/%m/%Y %H:%M:%S')

# 5. On transforme cette date en Index 
mon_tableau.set_index('Start_Time', inplace=True)
print(mon_tableau.head())

mon_tableau['Day-ahead Price (EUR/MWh)'] = pd.to_numeric(mon_tableau['Day-ahead Price (EUR/MWh)'], errors='coerce')
prix_moyen_par_jour = mon_tableau.groupby(mon_tableau.index.date)['Day-ahead Price (EUR/MWh)'].mean()
print(prix_moyen_par_jour.head(1000))