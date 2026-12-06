"""
generer_logs.py  -  Crée un fichier de logs d'exemple (données fictives)
========================================================================

On simule 7 jours de logs pour 4 services d'une application web.
Trois incidents sont cachés dedans, pour vérifier que le projet les retrouve :
  1. jour 2 : la base de données tombe pendant 40 minutes (beaucoup d'erreurs)
  2. jour 4 : le service de paiement devient très lent (timeouts)
  3. jour 6 : une attaque par force brute sur la connexion (échecs de login)

Pour le lancer :
    python src/generer_logs.py
"""

import os
import random
from datetime import datetime, timedelta

random.seed(42)  # pour avoir toujours le même fichier

DOSSIER = os.path.dirname(os.path.abspath(__file__))
SORTIE = os.path.join(DOSSIER, "..", "data", "app.log")

DEBUT = datetime(2026, 11, 2, 0, 0, 0)
NB_JOURS = 7

# Messages "normaux" de chaque service
MESSAGES_NORMAUX = {
    "api": [
        ("INFO", "GET /produits/{id} 200 en {ms} ms"),
        ("INFO", "GET /panier 200 en {ms} ms"),
        ("INFO", "POST /panier/ajout 201 en {ms} ms"),
        ("WARNING", "GET /produits/{id} 404 produit introuvable"),
    ],
    "auth": [
        ("INFO", "Connexion réussie pour l'utilisateur u{user}"),
        ("INFO", "Déconnexion de l'utilisateur u{user}"),
        ("WARNING", "Mot de passe incorrect pour l'utilisateur u{user}"),
    ],
    "paiement": [
        ("INFO", "Paiement accepté commande c{id} montant {montant} EUR en {ms} ms"),
        ("WARNING", "Paiement refusé commande c{id} : carte expirée"),
    ],
    "base_donnees": [
        ("INFO", "Requête exécutée en {ms} ms"),
        ("INFO", "Pool de connexions : {conn}/100 utilisées"),
    ],
}


def remplir(modele):
    """Remplace les {..} d'un message par des valeurs au hasard."""
    return modele.format(
        id=random.randint(1000, 9999), ms=random.randint(20, 300),
        user=random.randint(1, 500), montant=random.randint(10, 400),
        conn=random.randint(10, 60),
    )


def ligne(moment, niveau, service, message):
    return f"{moment:%Y-%m-%d %H:%M:%S} {niveau} [{service}] {message}"


def generer():
    lignes = []
    fin = DEBUT + timedelta(days=NB_JOURS)

    # Les 3 incidents (début, fin)
    panne_bdd = (DEBUT + timedelta(days=1, hours=14, minutes=10), DEBUT + timedelta(days=1, hours=14, minutes=50))
    lenteur_paiement = (DEBUT + timedelta(days=3, hours=20), DEBUT + timedelta(days=3, hours=21, minutes=30))
    force_brute = (DEBUT + timedelta(days=5, hours=3, minutes=5), DEBUT + timedelta(days=5, hours=3, minutes=35))

    moment = DEBUT
    while moment < fin:
        # Plus d'activité en journée qu'en pleine nuit
        actif = 8 <= moment.hour <= 22
        if random.random() < (0.9 if actif else 0.35):
            service = random.choice(list(MESSAGES_NORMAUX))
            niveau, modele = random.choices(MESSAGES_NORMAUX[service], weights=[6, 3, 3, 1][:len(MESSAGES_NORMAUX[service])])[0]
            lignes.append(ligne(moment, niveau, service, remplir(modele)))

        # Incident 1 : la base de données tombe
        if panne_bdd[0] <= moment < panne_bdd[1] and random.random() < 0.8:
            lignes.append(ligne(moment, "ERROR", "base_donnees", "Connexion refusée : impossible de joindre le serveur db-01:5432"))
            if random.random() < 0.5:
                lignes.append(ligne(moment, "ERROR", "api", f"GET /produits/{random.randint(1000, 9999)} 500 erreur interne (base indisponible)"))

        # Incident 2 : le paiement devient très lent
        if lenteur_paiement[0] <= moment < lenteur_paiement[1] and random.random() < 0.4:
            lignes.append(ligne(moment, "ERROR", "paiement", f"Timeout du prestataire bancaire après {random.randint(15000, 30000)} ms commande c{random.randint(1000, 9999)}"))

        # Incident 3 : force brute sur la connexion
        if force_brute[0] <= moment < force_brute[1]:
            for _ in range(random.randint(2, 5)):
                lignes.append(ligne(moment, "WARNING", "auth", f"Mot de passe incorrect pour l'utilisateur admin depuis l'IP 185.220.{random.randint(0, 255)}.{random.randint(1, 254)}"))

        moment += timedelta(seconds=random.randint(5, 25))

    os.makedirs(os.path.dirname(SORTIE), exist_ok=True)
    with open(SORTIE, "w", encoding="utf-8") as f:
        f.write("\n".join(lignes) + "\n")
    print(f"{len(lignes)} lignes de logs écrites dans data/app.log")


if __name__ == "__main__":
    generer()
