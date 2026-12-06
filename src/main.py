"""
main.py  -  Lance tout le projet en ligne de commande
======================================================

    python src/main.py                                  # analyse + incidents détectés
    python src/main.py "Que s'est-il passé le 2026-11-03 ?"   # pose une question

Étapes : lire les logs -> préparer -> détecter les anomalies -> (question à l'assistant)
Les résultats sont écrits dans le dossier resultats/.
"""

import os
import sys
import time

import preparation
import anomalies
from assistant import Assistant

DOSSIER = os.path.dirname(os.path.abspath(__file__))
FICHIER_LOGS = os.path.join(DOSSIER, "..", "data", "app.log")
RESULTATS = os.path.join(DOSSIER, "..", "resultats")


def analyser(chemin=FICHIER_LOGS):
    """Les 3 étapes, avec le temps passé. Renvoie (logs, documents, incidents)."""
    if not os.path.exists(chemin):
        import generer_logs
        generer_logs.generer()

    debut = time.time()
    logs = preparation.preparer(preparation.lire_logs(chemin))
    documents = preparation.creer_documents(logs)
    documents = anomalies.detecter(documents)
    incidents = anomalies.regrouper_incidents(documents)
    duree = time.time() - debut

    os.makedirs(RESULTATS, exist_ok=True)
    documents.to_csv(os.path.join(RESULTATS, "tranches_analysees.csv"), index=False, encoding="utf-8-sig")
    incidents.to_csv(os.path.join(RESULTATS, "incidents.csv"), index=False, encoding="utf-8-sig")

    print(f"{len(logs)} lignes de logs analysées en {duree:.1f} s")
    print(f"{logs['modele'].nunique()} types de messages différents, {len(documents)} tranches de 10 minutes")
    print(f"{len(incidents)} incident(s) détecté(s) :")
    for _, inc in incidents.iterrows():
        print(f"  - {inc['service']:<13} du {inc['debut']:%Y-%m-%d %H:%M} au {inc['fin']:%H:%M}  "
              f"({inc['nb_problemes']} erreurs/avertissements)")
    return logs, documents, incidents


if __name__ == "__main__":
    logs, documents, incidents = analyser()
    if len(sys.argv) > 1:
        question = " ".join(sys.argv[1:])
        print(f"\nQUESTION : {question}\n")
        print(Assistant(documents, incidents).repondre(question))
