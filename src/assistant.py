"""
assistant.py  -  ÉTAPE 3 : l'assistant IA qui répond aux questions sur les logs
================================================================================

Principe du RAG (Retrieval-Augmented Generation) :
  1. RECHERCHE : on cherche, parmi tous les résumés de logs, les 5 qui
     ressemblent le plus à la question (méthode TF-IDF de scikit-learn) ;
  2. GÉNÉRATION : on donne ces 5 résumés + la liste des incidents détectés
     à un LLM, avec la consigne de répondre UNIQUEMENT à partir de ces éléments.

Ainsi le LLM ne répond pas "de mémoire" : il s'appuie sur les vrais logs.

Le LLM est optionnel :
  - avec un LLM : variables d'environnement LLM_API_KEY, LLM_MODEL et,
    si besoin, LLM_BASE_URL (marche avec OpenAI, Mistral, ou Ollama en local) ;
  - sans LLM : l'assistant affiche directement les passages trouvés.
"""

import os
import re
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

NB_PASSAGES = 5

CONSIGNE = (
    "Tu es un assistant qui aide une équipe technique à comprendre des logs d'application. "
    "Réponds en français, de façon courte et claire, UNIQUEMENT à partir des éléments fournis. "
    "Cite les dates, heures et services concernés. Si les éléments ne permettent pas de répondre, dis-le."
)


class Assistant:

    def __init__(self, documents, incidents):
        self.documents = documents.reset_index(drop=True)
        self.incidents = incidents
        # On transforme chaque résumé en vecteur de mots (TF-IDF)
        # On ne garde que les mots d'au moins 3 lettres (pas les nombres ni "le", "de"...)
        self.vectoriseur = TfidfVectorizer(token_pattern=r"(?u)\b[^\W\d_]{3,}\b")
        self.vecteurs = self.vectoriseur.fit_transform(self.documents["texte"])

    def rechercher(self, question, n=NB_PASSAGES):
        """Renvoie les n résumés les plus proches de la question."""
        candidats = self.documents

        # Si la question contient une date (ex : 2026-11-03), on ne garde que ce jour-là
        date = re.search(r"\d{4}-\d{2}-\d{2}", question)
        if date:
            candidats = candidats[candidats["tranche"].dt.strftime("%Y-%m-%d") == date.group()]
            if candidats.empty:
                return candidats

        scores = cosine_similarity(self.vectoriseur.transform([question]), self.vecteurs[candidats.index]).ravel()
        # Bonus pour les tranches anormales ou avec des erreurs : ce sont souvent elles qu'on cherche
        scores = (scores
                  + 0.3 * candidats["anomalie"].to_numpy()
                  + 0.05 * (candidats["nb_erreurs"] + candidats["nb_warnings"] > 0).to_numpy())
        # On prend les meilleurs passages, au plus 2 par service, pour couvrir plusieurs pistes
        choisis, par_service = [], {}
        for i in scores.argsort()[::-1]:
            service = candidats.iloc[i]["service"]
            if par_service.get(service, 0) < 2:
                choisis.append(i)
                par_service[service] = par_service.get(service, 0) + 1
            if len(choisis) == n:
                break
        return candidats.iloc[choisis]

    def contexte(self, passages):
        """Le texte donné au LLM : incidents détectés + passages trouvés."""
        lignes = ["INCIDENTS DÉTECTÉS AUTOMATIQUEMENT :"]
        for _, inc in self.incidents.iterrows():
            lignes.append(f"- {inc['service']} du {inc['debut']:%Y-%m-%d %H:%M} au {inc['fin']:%Y-%m-%d %H:%M} "
                          f"({inc['nb_problemes']} erreurs/avertissements)")
        lignes.append("\nPASSAGES DE LOGS LES PLUS PROCHES DE LA QUESTION :")
        lignes += [f"- {t}" for t in passages["texte"]]
        return "\n".join(lignes)

    def repondre(self, question):
        passages = self.rechercher(question)
        contexte = self.contexte(passages)

        if not os.getenv("LLM_API_KEY"):
            return "(Mode sans LLM : voici les éléments trouvés)\n\n" + contexte

        from openai import OpenAI
        client = OpenAI(api_key=os.getenv("LLM_API_KEY"), base_url=os.getenv("LLM_BASE_URL") or None)
        reponse = client.chat.completions.create(
            model=os.getenv("LLM_MODEL", "gpt-4o-mini"),
            messages=[
                {"role": "system", "content": CONSIGNE},
                {"role": "user", "content": f"{contexte}\n\nQUESTION : {question}"},
            ],
            temperature=0,
        )
        return reponse.choices[0].message.content
