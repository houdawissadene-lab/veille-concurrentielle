"""Interface de démonstration du membre 4, distincte de la page de présentation commune.

Lancer : python -m streamlit run src/intelligence/demo_app.py
"""
from pathlib import Path

import streamlit as st

from src.intelligence.competitors import llm_swot_from_bundles
from src.intelligence.demo_data import make_demo_bundles
from src.intelligence.report import analyze_processed_bundles
from src.intelligence.llm_review import review_llm_categories
from src.pipeline import ROOT, run_pipeline

st.set_page_config(page_title="Intelligence - membre 4", layout="wide")
st.title("Veille concurrentielle — Couche Intelligence")
st.caption("Démonstration pédagogique — les entreprises et articles des exemples sont entièrement fictifs.")
source_choice = st.radio("Données affichées", ["Exemple enrichi (recommandé)", "Exemple original du pipeline"], horizontal=True)
st.info("Les données sont fictives. Les liens example.org ne sont pas de vraies sources d’information.")

@st.cache_data(show_spinner="Analyse des données...")
def load_data() -> list[dict]:
    return run_pipeline(ROOT / "data" / "samples" / "sample_raw.json", dry_run=True)


try:
    bundles = make_demo_bundles() if source_choice.startswith("Exemple enrichi") else load_data()
    report = analyze_processed_bundles(bundles)
except Exception as exc:
    st.error(f"Impossible de charger la démonstration : {exc}")
    st.stop()

st.header("1. Tendances hebdomadaires")
weekly = report["weekly_keyword_changes"]
if weekly:
    rows = [
        {"Semaine": week, "Mot-clé": keyword, "Mentions": values["count"],
         "Variation": values["change"], "Variation (%)": values["pct_change"],
         "Statut": values["status"]}
        for week, terms in weekly.items() for keyword, values in terms.items()
    ]
    st.dataframe(rows, width="stretch")
    for keyword in sorted({key for terms in weekly.values() for key in terms}):
        st.subheader(f"Évolution : {keyword}")
        st.line_chart(
            [{"Semaine": week, "Mentions": values[keyword]["count"]}
             for week, values in weekly.items()],
            x="Semaine", y="Mentions",
        )
else:
    st.info("Aucune date avec mot-clé n'a été trouvée dans l'échantillon.")

st.header("2. Comparaison des concurrents")
profiles = report["competitors"]["competitors"]
if not profiles:
    st.info("Aucun concurrent renseigné dans les données traitées.")
else:
    st.dataframe([
        {"Concurrent": p["competitor"], "Documents": p["document_count"],
         "Thèmes": ", ".join(p["topics"]), "Dernière publication": p["latest_publication"]}
        for p in profiles
    ], use_container_width=True)
    selected = st.selectbox("Choisir un concurrent", [p["competitor"] for p in profiles])
    profile = next(p for p in profiles if p["competitor"] == selected)
    st.subheader("Indications de prix (par devise)")
    st.json(profile["price_stats_by_currency"])

    st.header("3. SWOT fondée sur des sources")
    output = report["swot_by_competitor"][selected]
    for category, label in [
        ("strengths", "Forces"), ("weaknesses", "Faiblesses"),
        ("opportunities", "Opportunités"), ("threats", "Menaces"),
    ]:
        st.subheader(label)
        if not output["swot"][category]:
            st.write("Preuves insuffisantes.")
        for finding in output["swot"][category]:
            st.write(finding["statement"])
            for source_id in finding["source_ids"]:
                source = output["sources"][source_id]
                st.caption(f"Source : {source['title']} — {source['url']}")
    st.warning("SWOT indicative : toute conclusion doit être vérifiée dans les articles.")

    st.header("4. SWOT avec LLM local (optionnel)")
    st.caption("Modèle local : Ollama llama3.2:1b. Les données ne partent pas vers un service distant.")
    st.caption("Le petit modèle peut prendre du temps. Une indication apparaîtra pendant la génération.")
    if "llm_results" not in st.session_state:
        st.session_state.llm_results = {}
    if st.button("Générer la SWOT avec le LLM", key="generate_llm_swot"):
        with st.spinner("Ollama analyse les articles… La génération est en cours.", show_time=True):
            try:
                generated_result = llm_swot_from_bundles(selected, bundles)
                st.session_state.llm_results[selected] = {"result": generated_result}
            except (ValueError, OSError) as exc:
                st.session_state.llm_results[selected] = {"error": str(exc)}
            except Exception as exc:
                st.session_state.llm_results[selected] = {"error": f"{type(exc).__name__} : {exc}"}
    llm_state = st.session_state.llm_results.get(selected)
    if llm_state:
        if "error" in llm_state:
            st.error(f"Impossible de générer la SWOT : {llm_state['error']}")
        else:
            generated = llm_state["result"]
            st.success("Réponse du modèle reçue et analysée.")
            st.warning("Attention : il s'agit de propositions générées par IA, pas de conclusions vérifiées. Un identifiant de source valide ne prouve pas que la phrase est fidèle au texte.")
            article_by_id = {
                str(row.get("record_id") or (row.get("document_record") or {}).get("record_id")):
                    (row.get("document_record") or {}).get("clean_text", "")
                for row in bundles
            }
            dropped = generated.get("dropped_unsupported_findings", 0)
            if dropped:
                st.warning(f"{dropped} proposition(s) sans référence valide ont été écartées.")
            if not any(generated["swot"].values()):
                st.info("Le modèle n'a produit aucune conclusion avec une référence valide. Les sources n'ont pas été inventées.")
            reviewed, rejected = review_llm_categories(generated["swot"], article_by_id)
            if rejected:
                st.warning(f"{rejected} référence(s) ont été écartées : leur texte ne contient aucun signal de la catégorie proposée.")
            for category, label in [("strengths", "Forces"), ("weaknesses", "Faiblesses"),
                                    ("opportunities", "Opportunités"), ("threats", "Menaces")]:
                st.subheader(label)
                if not reviewed[category]:
                    st.info("Aucun signal de cette catégorie soutenu par les règles explicites.")
                for item in reviewed[category]:
                    source_id = item["source_id"]
                    st.write(f"> {item['source_text']}")
                    source = generated["sources"][source_id]
                    st.caption(f"Exemple fictif : {source['title']} — {source['url']}")
                    with st.expander("Suggestion originale du LLM (non vérifiée)"):
                        st.write(item["llm_statement"])
            st.caption("Filtrage automatique par mots-clés uniquement : une classification conservée reste à vérifier humainement. Les données sont fictives.")
