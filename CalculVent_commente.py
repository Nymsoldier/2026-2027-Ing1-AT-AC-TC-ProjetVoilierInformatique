import numpy as np      # numpy : bibliothèque de calcul numérique (tableaux, génération de suites de nombres)
import pandas as pd     # pandas : bibliothèque de manipulation de tableaux de données (DataFrame) et export CSV
import requests         # requests : bibliothèque pour envoyer des requêtes HTTP (ici vers l'API météo)

# A MODIFIER : Définition de la grille (début, fin, pas)
# Latitude : on part de 43.0°, on va jusqu'à 43.5°, avec un point tous les 0.1°
lat_start, lat_end, lat_step = 43.0, 43.5, 0.1
# Longitude : on part de 5.0°, on va jusqu'à 5.5°, avec un point tous les 0.1°
lon_start, lon_end, lon_step = 5.0, 5.5, 0.1

# ----------------------------------------------------------------------
# (Dans le fichier d'origine, cette ligne de tirets n'était pas précédée d'un "#",
#  ce qui provoque une erreur de syntaxe en Python : je l'ai transformée en commentaire.)

# Crée la liste des latitudes : np.arange génère les valeurs de lat_start à lat_end.
# On ajoute lat_step/2 à lat_end pour que la borne de fin soit bien incluse
# (à cause des petites erreurs d'arrondi des nombres décimaux).
# np.round(..., 4) arrondit à 4 décimales pour éviter des valeurs du type 43.30000000000001.
lats_axis = np.round(np.arange(lat_start, lat_end + lat_step / 2, lat_step), 4)
# Même chose pour les longitudes
lons_axis = np.round(np.arange(lon_start, lon_end + lon_step / 2, lon_step), 4)

# Construit la liste de tous les points de la grille : toutes les combinaisons (latitude, longitude).
# La double boucle "for la ... for lo ..." parcourt chaque latitude, puis pour chacune toutes les longitudes.
# float(...) convertit les types numpy en float Python classiques (nécessaire pour l'écriture dans l'URL).
points = [(float(la), float(lo)) for la in lats_axis for lo in lons_axis]
# Affiche le nombre total de points de la grille (ex. 6 x 6 = 36)
print(f"Nombre de points : {len(points)}")

# 2. Appels par lots, pour éviter une URL trop longue
# Adresse de l'API Open-Meteo qui fournit les prévisions météo
url = "https://api.open-meteo.com/v1/forecast"
# Taille d'un lot : on demande au maximum 100 points par requête
BATCH = 100
# Liste qui va stocker les tableaux (DataFrames) obtenus pour chaque point
frames = []

# Boucle sur la liste des points, par pas de 100 : start vaut 0, 100, 200, ...
for start in range(0, len(points), BATCH):
    # Extrait le lot courant : les points de l'indice "start" à "start + 100"
    batch = points[start:start + BATCH]

    # Dictionnaire des paramètres envoyés à l'API
    params = {
        # Liste des latitudes du lot, séparées par des virgules : "43.0,43.0,43.0,..."
        "latitude": ",".join(str(p[0]) for p in batch),
        # Liste des longitudes du lot, dans le même ordre : "5.0,5.1,5.2,..."
        "longitude": ",".join(str(p[1]) for p in batch),
        # Données demandées, heure par heure : vitesse et direction du vent à 10 m d'altitude
        "hourly": "wind_speed_10m,wind_direction_10m",
        # Unité de la vitesse du vent : nœuds ("kn")
        "wind_speed_unit": "kn",
        # Nombre de jours de prévision (2 jours = 48 heures)
        "forecast_days": 2,
        # Fuseau horaire des heures renvoyées : UTC
        "timezone": "UTC",
    }

    # Envoie la requête HTTP GET à l'API avec les paramètres
    r = requests.get(url, params=params)
    # Lève une exception si le serveur renvoie une erreur (code 4xx ou 5xx)
    r.raise_for_status()
    # Convertit la réponse (au format JSON) en objet Python (dict ou liste)
    data = r.json()

    # Un seul point demandé -> dict ; plusieurs -> liste
    # Si l'API a renvoyé un seul dictionnaire (un seul point), on le met dans une liste
    # pour pouvoir traiter tous les cas de la même façon ensuite.
    if isinstance(data, dict):
        data = [data]

    # Parcourt en parallèle les points demandés (batch) et les réponses de l'API (data).
    # zip associe le 1er point demandé à la 1ère réponse, le 2e à la 2e, etc.
    for (lat_req, lon_req), point in zip(batch, data):
        # "hourly" contient les listes de valeurs heure par heure pour ce point
        h = point["hourly"]
        # Crée un tableau avec une ligne par heure et 3 colonnes :
        df = pd.DataFrame({
            "time": h["time"],                              # date et heure (ex. "2026-12-04T10:00")
            "wind_speed_10m_kn": h["wind_speed_10m"],       # vitesse du vent en nœuds
            "wind_direction_10m_deg": h["wind_direction_10m"],  # direction d'où vient le vent, en degrés
        })
        df["latitude"] = lat_req            # coordonnée demandée (ajoute la colonne latitude, même valeur sur toutes les lignes)
        df["longitude"] = lon_req           # coordonnée demandée (colonne longitude)
        df["lat_modele"] = point["latitude"]    # coordonnée du point de grille du modèle (peut différer légèrement de celle demandée)
        df["lon_modele"] = point["longitude"]   # idem pour la longitude
        # Ajoute le tableau de ce point à la liste globale
        frames.append(df)

# 3. Tableau final : une ligne par (point, heure)
# Colle tous les tableaux les uns sous les autres en un seul grand tableau.
# ignore_index=True renumérote les lignes de 0 à N-1.
result = pd.concat(frames, ignore_index=True)
# Ne garde que les colonnes utiles, dans l'ordre voulu
# (on retire lat_modele et lon_modele, qui ne sont pas exportées)
result = result[["time", "latitude", "longitude",
                 "wind_speed_10m_kn", "wind_direction_10m_deg"]]

# Affiche les 10 premières lignes pour vérification
print(result.head(10))
# Affiche le nombre total de lignes (nb de points x nb d'heures)
print(f"{len(result)} lignes")

# Enregistre le tableau dans le fichier "vent_grille.csv" (créé à côté du script).
# index=False : on n'écrit pas la colonne des numéros de ligne.
result.to_csv("vent_grille.csv", index=False)
