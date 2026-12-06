"""
app.py  -  L'interface web (Streamlit)
=======================================

    streamlit run src/app.py

Trois onglets : vue d'ensemble, incidents détectés, poser une question à l'assistant.
"""

import os
import streamlit as st

import main
from assistant import Assistant

st.set_page_config(page_title="Assistant IA pour les logs", page_icon="🔎", layout="wide")
st.title("🔎 Assistant IA pour analyser des logs")


@st.cache_data
def charger():
    return main.analyser()


logs, documents, incidents = charger()

col1, col2, col3, col4 = st.columns(4)
col1.metric("Lignes de logs", f"{len(logs):,}".replace(",", " "))
col2.metric("Erreurs", int((logs["niveau"] == "ERROR").sum()))
col3.metric("Types de messages", logs["modele"].nunique())
col4.metric("Incidents détectés", len(incidents))

vue, liste, question = st.tabs(["📈 Vue d'ensemble", "🚨 Incidents", "💬 Poser une question"])

with vue:
    st.subheader("Erreurs et avertissements par heure")
    par_heure = (logs[logs["niveau"] != "INFO"]
                 .groupby([logs["date"].dt.floor("h"), "service"]).size()
                 .unstack(fill_value=0))
    st.line_chart(par_heure)

    st.subheader("Messages les plus fréquents")
    st.dataframe(logs["modele"].value_counts().head(15).rename("nombre"), width="stretch")

with liste:
    st.subheader("Incidents détectés automatiquement")
    st.caption("Une tranche est signalée quand la règle statistique ET le modèle Isolation Forest sont d'accord.")
    st.dataframe(incidents, width="stretch", hide_index=True)

with question:
    assistant = Assistant(documents, incidents)
    if not os.getenv("LLM_API_KEY"):
        st.info("Aucun LLM configuré : l'assistant affiche les passages trouvés. "
                "Ajoute LLM_API_KEY (et LLM_MODEL) pour des réponses rédigées.")
    exemples = ["Que s'est-il passé le 2026-11-03 ?", "Pourquoi le paiement a-t-il échoué ?",
                "Y a-t-il eu une attaque sur la connexion ?"]
    choix = st.selectbox("Exemples de questions", [""] + exemples)
    texte = st.text_input("Ta question", value=choix)
    if texte:
        with st.spinner("Recherche dans les logs..."):
            st.markdown(assistant.repondre(texte))
