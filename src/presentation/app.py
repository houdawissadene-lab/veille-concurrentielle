"""Couche 6 - Presentation : les 5 étapes du parcours utilisateur."""
import streamlit as st

from src.intelligence.analyzer import keyword_trends
from src.pipeline import run
from src.storage.database import Storage

st.title("Veille concurrentielle")

st.header("1. Définir l'objectif")
goal = st.text_input("Objectif", "Surveiller les concurrents et trouver des opportunités")

st.header("2. Choisir les thèmes")
topics = st.multiselect(
    "Thèmes", ["Innovation produit", "Stratégie de prix", "Tendances du marché"]
)

st.header("3. Saisir les mots-clés")
text = st.text_input("Mots-clés (séparés par des virgules)", "AI, cloud, pricing, features")
keywords = [k.strip() for k in text.split(",") if k.strip()]

st.header("4. Vérifier et lancer")
st.write(f"Objectif : {goal}")
st.write(f"Thèmes : {', '.join(topics) or 'aucun'}")
st.write(f"Mots-clés : {', '.join(keywords) or 'aucun'}")
if st.button("Lancer la collecte", disabled=not keywords):
    run(keywords)

st.header("5. Résultats")
storage = Storage()
docs = storage.load_clean()
storage.close()

trends = keyword_trends(docs)
if trends:
    st.bar_chart(trends)

st.subheader(f"Documents ({len(docs)})")
for d in docs:
    st.markdown(f"**{d.title}** ({d.source})")
    st.write(d.content)
