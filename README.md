# 🔎 Assistant IA pour analyser des logs (RAG)

Un assistant qui **lit des milliers de lignes de logs**, **détecte automatiquement les incidents** et **répond en français** à des questions comme *« Pourquoi le paiement a-t-il échoué ? »*.

`Python` · `pandas` · `scikit-learn` · `RAG` · `LLM` · `Streamlit` · `Docker`

---

## 🎯 Le problème

Quand une application tombe en panne, les équipes doivent fouiller des milliers de lignes de logs pour comprendre ce qui s'est passé. Ce projet automatise ce travail :

1. **Préparer** les logs : les découper, les nettoyer et les résumer
2. **Détecter** les moments anormaux, sans règle écrite à la main pour chaque erreur
3. **Répondre** aux questions en langage naturel, en s'appuyant sur les vrais logs (RAG)

## ⚙️ Comment ça marche

```
 app.log  ──►  1. PRÉPARATION  ──►  2. DÉTECTION D'ANOMALIES  ──►  3. ASSISTANT (RAG)
 28 560        • découpage en       • règle statistique            • recherche des passages
 lignes          colonnes             (z-score robuste)              les plus proches (TF-IDF)
               • modèles de         • Isolation Forest             • réponse rédigée par
                 messages            • alerte si les deux            un LLM à partir de
               • résumés par           méthodes sont d'accord        ces passages
                 tranche de 10 min
```

**Étape 1 : préparation** (`src/preparation.py`)
- Chaque ligne est découpée en date, niveau, service et message.
- Les parties qui changent (identifiants, nombres, adresses IP) sont remplacées par des étiquettes. *« commande c1234 »* et *« commande c5678 »* deviennent le même modèle *« commande \<ID\> »*. Les 28 560 lignes se ramènent ainsi à **15 types de messages**.
- Les logs sont regroupés par service et par tranche de 10 minutes, et chaque tranche reçoit un court résumé.

**Étape 2 : détection d'anomalies** (`src/anomalies.py`)
- **Règle statistique** : une tranche est suspecte quand son nombre d'erreurs dépasse largement l'habitude du service (z-score robuste > 4).
- **Isolation Forest** : un modèle de machine learning repère les tranches qui ne ressemblent pas aux autres.
- Une anomalie est retenue seulement si **les deux méthodes sont d'accord**, ce qui limite les fausses alertes.

**Étape 3 : assistant RAG** (`src/assistant.py`)
- La question est comparée à tous les résumés (TF-IDF) pour garder les 5 plus pertinents.
- Ces passages et la liste des incidents sont transmis à un LLM, avec la consigne de répondre **uniquement** à partir de ces éléments.
- Le LLM est au choix : OpenAI, Mistral, ou **Ollama en local et gratuit**. Sans LLM, l'assistant affiche les passages trouvés.

## ✅ Résultats

Le jeu de logs d'exemple contient 7 jours d'activité pour 4 services, avec **3 incidents cachés**. Le projet les retrouve tous, **sans aucune fausse alerte** :

| Incident caché | Détecté |
|---|---|
| Panne de la base de données (03/11, 14h10–14h50) | ✅ `base_donnees` et `api` de 14:10 à 14:50 |
| Lenteur du prestataire de paiement (05/11, 20h–21h30) | ✅ `paiement` de 20:00 à 21:30 |
| Attaque par force brute sur la connexion admin (07/11, 3h05–3h35) | ✅ `auth` de 03:00 à 03:40 |

L'analyse des 28 560 lignes prend environ **5 secondes**. Le détail est dans `resultats/incidents.csv`.

## 🖥️ Interface

Interface web Streamlit en 3 onglets :
- **Vue d'ensemble** : indicateurs clés, erreurs par heure et par service, messages les plus fréquents
- **Incidents** : la liste des incidents détectés
- **Poser une question** : l'assistant, avec des exemples de questions

## ▶️ Lancer le projet

**Avec Docker**
```bash
docker build -t assistant-logs .
docker run -p 8501:8501 assistant-logs
# puis ouvrir http://localhost:8501
```

**Sans Docker**
```bash
pip install -r requirements.txt
python src/generer_logs.py                               # crée les logs d'exemple
python src/main.py                                       # analyse et incidents détectés
python src/main.py "Que s'est-il passé le 2026-11-03 ?"  # poser une question
streamlit run src/app.py                                 # interface web
```

**Pour activer le LLM**, copie `.env.example` en `.env` et remplis-le, puis :
```bash
docker run -p 8501:8501 --env-file .env assistant-logs
```

## 🗂️ Structure

```
├── src/
│   ├── generer_logs.py   # crée 7 jours de logs d'exemple avec 3 incidents cachés
│   ├── preparation.py    # étape 1 : lecture, nettoyage, résumés
│   ├── anomalies.py      # étape 2 : z-score robuste + Isolation Forest
│   ├── assistant.py      # étape 3 : recherche TF-IDF + LLM (RAG)
│   ├── main.py           # lance tout en ligne de commande
│   └── app.py            # interface web Streamlit
├── resultats/incidents.csv
├── Dockerfile
├── requirements.txt
└── .env.example          # modèle de configuration du LLM (la vraie clé reste dans .env, jamais sur GitHub)
```

## 📝 Note

Les logs sont **générés** par `src/generer_logs.py`. Ce sont des données fictives réalistes, ce qui permet de savoir exactement où sont les incidents et de vérifier que la détection fonctionne. Le code accepte n'importe quel fichier au format `AAAA-MM-JJ HH:MM:SS NIVEAU [service] message`.
