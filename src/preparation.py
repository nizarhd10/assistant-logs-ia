"""
preparation.py  -  ÉTAPE 1 : lire les logs et les préparer pour l'assistant
============================================================================

Ce fichier fait trois choses :
  1. lire chaque ligne de log et la découper en colonnes
     (date, niveau, service, message) ;
  2. créer un "modèle" de message : on remplace les nombres, les IP et les
     identifiants par des étiquettes. Ainsi "commande c1234" et "commande c5678"
     deviennent le même message "commande <ID>", ce qui permet de les compter ;
  3. regrouper les logs par tranches de 10 minutes et par service, et écrire
     un court résumé de chaque tranche. Ces résumés sont les "documents" que
     l'assistant IA va chercher pour répondre aux questions (principe du RAG).
"""

import re
import pandas as pd

# Une ligne ressemble à : 2026-11-02 14:10:05 ERROR [base_donnees] Connexion refusée ...
FORMAT_LIGNE = re.compile(r"^(\S+ \S+) (\w+) \[(\w+)\] (.*)$")

TAILLE_TRANCHE = "10min"

# Une courte description de chaque service, ajoutée aux résumés pour aider la recherche
DESCRIPTION_SERVICES = {
    "api": "site web et API",
    "auth": "authentification, connexion des utilisateurs",
    "paiement": "paiement des commandes par carte bancaire",
    "base_donnees": "base de données",
}


def lire_logs(chemin):
    """Lit le fichier de logs et renvoie un tableau (une ligne de log = une ligne)."""
    lignes, ignorees = [], 0
    with open(chemin, encoding="utf-8") as f:
        for texte in f:
            morceaux = FORMAT_LIGNE.match(texte.strip())
            if morceaux:
                lignes.append(morceaux.groups())
            elif texte.strip():
                ignorees += 1    # ligne mal formée : on la compte mais on ne la garde pas

    df = pd.DataFrame(lignes, columns=["date", "niveau", "service", "message"])
    df["date"] = pd.to_datetime(df["date"])
    if ignorees:
        print(f"Attention : {ignorees} lignes mal formées ignorées")
    return df


def modele_de_message(message):
    """Remplace ce qui change d'une ligne à l'autre par une étiquette."""
    message = re.sub(r"\b\d{1,3}(\.\d{1,3}){3}\b", "<IP>", message)    # adresses IP
    message = re.sub(r"\b[a-z]\d+\b", "<ID>", message)                  # u123, c4567
    message = re.sub(r"\d+", "<N>", message)                            # autres nombres
    return message


def preparer(df):
    """Ajoute la colonne 'modele' et la tranche de 10 minutes de chaque ligne."""
    df = df.copy()
    df["modele"] = df["message"].apply(modele_de_message)
    df["tranche"] = df["date"].dt.floor(TAILLE_TRANCHE)
    return df


def creer_documents(df):
    """
    Un document = un service pendant 10 minutes, résumé en quelques phrases.
    Exemple :
      "Le 2026-11-03 de 14:10 à 14:20, service base_donnees : 54 lignes,
       45 ERROR, 0 WARNING. Messages les plus fréquents : Connexion refusée... (45 fois)"
    """
    documents = []
    for (tranche, service), groupe in df.groupby(["tranche", "service"]):
        niveaux = groupe["niveau"].value_counts()
        frequents = groupe["modele"].value_counts().head(3)
        exemple = groupe[groupe["niveau"] != "INFO"]["message"].head(1).tolist()

        texte = (
            f"Le {tranche:%Y-%m-%d} de {tranche:%H:%M} à {(tranche + pd.Timedelta(TAILLE_TRANCHE)):%H:%M}, "
            f"service {service} ({DESCRIPTION_SERVICES.get(service, service)}) : {len(groupe)} lignes, "
            f"{niveaux.get('ERROR', 0)} ERROR, {niveaux.get('WARNING', 0)} WARNING. "
            "Messages les plus fréquents : "
            + " ; ".join(f"{m} ({n} fois)" for m, n in frequents.items())
            + "."
        )
        if exemple:
            texte += f" Exemple : {exemple[0]}"

        documents.append({
            "tranche": tranche, "service": service,
            "nb_lignes": len(groupe), "nb_erreurs": int(niveaux.get("ERROR", 0)),
            "nb_warnings": int(niveaux.get("WARNING", 0)), "texte": texte,
        })
    return pd.DataFrame(documents)
