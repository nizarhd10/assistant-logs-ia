"""
anomalies.py  -  ÉTAPE 2 : détecter automatiquement les moments anormaux
=========================================================================

Pour chaque service et chaque tranche de 10 minutes, on regarde le nombre
d'erreurs et d'avertissements. Une tranche est anormale quand ce nombre est
beaucoup plus élevé que d'habitude POUR CE SERVICE.

Deux méthodes, qui doivent être d'accord :
  1. Une règle statistique simple (le "z-score robuste") :
        écart = (valeur - médiane) / dispersion habituelle
     Si l'écart dépasse 4, la tranche est suspecte.
  2. Un modèle de machine learning, Isolation Forest (scikit-learn) :
     il apprend à quoi ressemble une tranche "normale" et repère celles
     qui sont faciles à isoler des autres.

Une tranche est déclarée anomalie seulement si les DEUX méthodes la signalent :
on évite ainsi les fausses alertes.
"""

import pandas as pd
from sklearn.ensemble import IsolationForest

SEUIL_ECART = 4         # au-delà, la règle statistique signale la tranche
MINIMUM_PROBLEMES = 5   # en dessous de 5 erreurs+warnings, on ne signale jamais


def ecart_robuste(valeurs):
    """Z-score robuste : utilise la médiane, peu sensible aux valeurs extrêmes."""
    mediane = valeurs.median()
    dispersion = (valeurs - mediane).abs().median() * 1.4826
    if dispersion == 0:
        dispersion = valeurs.std() or 1
    return (valeurs - mediane) / dispersion


def detecter(documents):
    """Ajoute aux documents les colonnes 'ecart', 'score_ia' et 'anomalie'."""
    df = documents.copy()
    df["problemes"] = df["nb_erreurs"] + df["nb_warnings"]

    resultats = []
    for service, groupe in df.groupby("service"):
        groupe = groupe.copy()

        # Méthode 1 : règle statistique
        groupe["ecart"] = ecart_robuste(groupe["problemes"]).round(1)
        regle = (groupe["ecart"] > SEUIL_ECART) & (groupe["problemes"] >= MINIMUM_PROBLEMES)

        # Méthode 2 : Isolation Forest
        variables = groupe[["nb_lignes", "nb_erreurs", "nb_warnings"]]
        modele = IsolationForest(contamination=0.02, random_state=42).fit(variables)
        groupe["score_ia"] = (-modele.score_samples(variables)).round(3)  # plus c'est haut, plus c'est bizarre
        ia = modele.predict(variables) == -1

        groupe["anomalie"] = regle & ia
        resultats.append(groupe)

    df = pd.concat(resultats).sort_values("tranche")
    # On l'écrit aussi dans le résumé, pour que l'assistant retrouve ces tranches
    df.loc[df["anomalie"], "texte"] += (" ANOMALIE : activité anormale détectée "
                                        "(pic d'erreurs ou d'avertissements : panne, incident ou attaque possible).")
    return df


def regrouper_incidents(anomalies):
    """
    Plusieurs tranches anormales qui se suivent (même service) = un seul incident.
    Renvoie un tableau d'incidents : service, début, fin, nombre de problèmes.
    """
    a = anomalies[anomalies["anomalie"]].sort_values(["service", "tranche"])
    incidents = []
    for service, groupe in a.groupby("service"):
        debut = precedent = None
        total = 0
        exemple = ""
        for _, ligne in groupe.iterrows():
            if precedent is not None and ligne["tranche"] - precedent > pd.Timedelta("20min"):
                incidents.append((service, debut, precedent, total, exemple))
                debut, total = None, 0
            if debut is None:
                debut, exemple = ligne["tranche"], ligne["texte"]
            precedent = ligne["tranche"]
            total += ligne["problemes"]
        incidents.append((service, debut, precedent, total, exemple))

    df = pd.DataFrame(incidents, columns=["service", "debut", "fin", "nb_problemes", "resume"])
    df["fin"] = df["fin"] + pd.Timedelta("10min")
    return df.sort_values("debut").reset_index(drop=True)
