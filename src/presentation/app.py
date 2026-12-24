"""Couche 6 - Presentation : interface Radar Marché reliée au backend."""
import csv
import io
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT_DIR = str(Path(__file__).resolve().parents[2])
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import streamlit as st

from src.intelligence.analyzer import keyword_trends
from src.pipeline import run
from src.storage.database import Storage

st.set_page_config(
    page_title="Radar Marché — Veille concurrentielle",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ── État de session ──────────────────────────────────────────────────────────
if "active_step" not in st.session_state:
    st.session_state.active_step = 3
if "run_history" not in st.session_state:
    st.session_state.run_history = []
if "last_run_ok" not in st.session_state:
    st.session_state.last_run_ok = False
if "cfg_goal" not in st.session_state:
    st.session_state.cfg_goal = "Surveiller les concurrents et trouver des opportunités"
if "cfg_theme" not in st.session_state:
    st.session_state.cfg_theme = "Stratégie de prix"
if "cfg_keywords" not in st.session_state:
    st.session_state.cfg_keywords = "AI, cloud, pricing, features"
if "cfg_source_types" not in st.session_state:
    st.session_state.cfg_source_types = ["rss", "html"]
if "cfg_custom_url_type" not in st.session_state:
    st.session_state.cfg_custom_url_type = "html"
if "cfg_custom_urls" not in st.session_state:
    st.session_state.cfg_custom_urls = ""
if "cfg_social_platforms" not in st.session_state:
    st.session_state.cfg_social_platforms = []

# ── CSS inspiré de la maquette Radar Marché ──────────────────────────────────
st.markdown(
    """
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&display=swap');

html, body, [class*="css"] {
    font-family: 'DM Sans', system-ui, -apple-system, sans-serif !important;
    color: #1F1B2E;
}
.stApp {
    background-color: #F7F6F2;
}
header[data-testid="stHeader"] {
    display: none;
}
.block-container {
    max-width: 1200px !important;
    padding-top: 1.2rem !important;
    padding-bottom: 3rem !important;
}
.rm-header {
    background: #FFFFFF;
    border: 1px solid #E7E3DA;
    border-radius: 12px;
    padding: 14px 24px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 12px;
}
.rm-brand {
    display: flex;
    align-items: center;
    gap: 10px;
    font-weight: 700;
    font-size: 19px;
    color: #1F1B2E;
    letter-spacing: -0.01em;
}
.rm-badge-projet {
    background: #F1EEFC;
    color: #3A2399;
    font-size: 13px;
    font-weight: 600;
    padding: 6px 12px;
    border-radius: 8px;
}
.rm-card {
    background: #FFFFFF;
    border: 1px solid #E7E3DA;
    border-radius: 12px;
    padding: 24px;
    margin-bottom: 20px;
}
.rm-kpi {
    border: 1px solid #E7E3DA;
    border-radius: 10px;
    padding: 14px;
    background: #FFFFFF;
}
.rm-kpi-label {
    font-size: 12px;
    color: #5E5870;
}
.rm-kpi-value {
    font-size: 20px;
    font-weight: 700;
    margin-top: 4px;
    color: #1F1B2E;
}
.rm-pill-ok {
    background: #DCFCE7;
    color: #166534;
    border-radius: 999px;
    padding: 2px 10px;
    font-size: 12px;
    font-weight: 600;
}
.rm-pill-warn {
    background: #E2DBFA;
    color: #3A2399;
    border-radius: 999px;
    padding: 2px 10px;
    font-size: 12px;
    font-weight: 600;
}
.rm-stepper {
    display: grid;
    grid-template-columns: repeat(6, minmax(0, 1fr));
    gap: 8px;
    margin-top: 12px;
}
.rm-step-item {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 6px;
    text-align: center;
}
.rm-dot-done {
    width: 28px; height: 28px; border-radius: 999px;
    background: #16A34A; color: #FFFFFF;
    display: inline-flex; align-items: center; justify-content: center;
    font-size: 13px; font-weight: 700;
}
.rm-dot-idle {
    width: 28px; height: 28px; border-radius: 999px;
    border: 1px solid #CBD5E1; color: #64748B;
    display: inline-flex; align-items: center; justify-content: center;
    font-size: 13px; font-weight: 600;
}
div.stButton > button[kind="primary"] {
    background-color: #5B3FD6 !important;
    border-color: #5B3FD6 !important;
    color: #FFFFFF !important;
    font-weight: 600 !important;
    border-radius: 8px !important;
}
</style>
""",
    unsafe_allow_html=True,
)

# ── En-tête Radar Marché ─────────────────────────────────────────────────────
st.markdown(
    """
<div class="rm-header">
  <div class="rm-brand">
    <svg width="30" height="30" viewBox="0 0 32 32" aria-hidden="true">
      <rect width="32" height="32" rx="9" fill="#5B3FD6"></rect>
      <path d="M8 21l5-6 4 3 7-9" fill="none" stroke="#FFFFFF" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"></path>
    </svg>
    Radar Marché
  </div>
  <div class="rm-badge-projet">Projet : Veille concurrentielle</div>
</div>
""",
    unsafe_allow_html=True,
)

# ── Barre de navigation 5 étapes ─────────────────────────────────────────────
steps = [
    (1, "1. Projets"),
    (2, "2. Configurer"),
    (3, "3. Collecter"),
    (4, "4. Analyser"),
    (5, "5. Rapporter"),
]
nav_cols = st.columns(5)
for idx, (step_num, label) in enumerate(steps):
    with nav_cols[idx]:
        btn_type = "primary" if st.session_state.active_step == step_num else "secondary"
        if st.button(label, key=f"nav_{step_num}", use_container_width=True, type=btn_type):
            st.session_state.active_step = step_num
            st.rerun()

# ── Chargement des données backend ───────────────────────────────────────────
storage = Storage()
raw_docs = storage.load_raw()
clean_docs = storage.load_clean()
storage.close()

keywords_list = [k.strip() for k in st.session_state.cfg_keywords.split(",") if k.strip()]
custom_urls_list = [u.strip() for u in st.session_state.cfg_custom_urls.splitlines() if u.strip()]

# ── ÉTAPE 1 : Projets ────────────────────────────────────────────────────────
if st.session_state.active_step == 1:
    st.markdown('<div class="rm-card">', unsafe_allow_html=True)
    st.subheader("Vue d'ensemble du projet")
    st.write(f"**Objectif :** {st.session_state.cfg_goal}")
    st.write(f"**Thème :** {st.session_state.cfg_theme}")
    st.write(f"**Mots-clés suivis :** {', '.join(keywords_list) or 'Aucun'}")
    c1, c2, c3 = st.columns(3)
    c1.metric("Documents bruts", len(raw_docs))
    c2.metric("Documents valides", len(clean_docs))
    c3.metric("Exécutions", len(st.session_state.run_history))
    st.markdown("</div>", unsafe_allow_html=True)

# ── ÉTAPE 2 : Configurer ─────────────────────────────────────────────────────
elif st.session_state.active_step == 2:
    st.markdown('<div class="rm-card">', unsafe_allow_html=True)
    st.subheader("Configuration de la veille")
    st.session_state.cfg_goal = st.text_input("Objectif", st.session_state.cfg_goal)
    preset_themes = ["Innovation produit", "Stratégie de prix", "Tendances du marché", "Autre (personnalisé)"]
    idx_theme = preset_themes.index(st.session_state.cfg_theme) if st.session_state.cfg_theme in preset_themes else 3
    selected_theme = st.selectbox("Thème de recherche", preset_themes, index=idx_theme)
    if selected_theme == "Autre (personnalisé)":
        st.session_state.cfg_theme = st.text_input("Thème personnalisé", st.session_state.cfg_theme)
    else:
        st.session_state.cfg_theme = selected_theme

    st.session_state.cfg_keywords = st.text_input("Mots-clés (séparés par des virgules)", st.session_state.cfg_keywords)
    st.session_state.cfg_source_types = st.multiselect(
        "Types de sources à activer",
        ["rss", "html", "social_api"],
        default=st.session_state.cfg_source_types,
    )
    st.session_state.cfg_custom_url_type = st.radio(
        "Type des URLs saisies ci-dessous",
        ["html", "rss"],
        index=0 if st.session_state.cfg_custom_url_type == "html" else 1,
        horizontal=True,
    )
    st.session_state.cfg_custom_urls = st.text_area(
        "URLs personnalisées (une par ligne, optionnel)",
        st.session_state.cfg_custom_urls,
    )
    if "social_api" in st.session_state.cfg_source_types:
        st.session_state.cfg_social_platforms = st.multiselect(
            "APIs réseaux sociaux à interroger",
            ["Reddit", "Mastodon", "Bluesky"],
            default=st.session_state.cfg_social_platforms,
        )
    st.success("Configuration enregistrée dans la session.")
    st.markdown("</div>", unsafe_allow_html=True)

# ── ÉTAPE 3 : Collecter et qualité des données (écran principal) ─────────────
elif st.session_state.active_step == 3:
    st.markdown('<div class="rm-card">', unsafe_allow_html=True)
    h_col1, h_col2 = st.columns([3, 1])
    with h_col1:
        st.markdown("### Lancer une collecte")
        st.caption("Le pipeline enchaîne : exploration, extraction, nettoyage, stockage, analyses et alertes.")
    with h_col2:
        can_run = bool(keywords_list and st.session_state.cfg_theme and st.session_state.cfg_source_types)
        if st.button("Collecter maintenant", type="primary", disabled=not can_run, use_container_width=True):
            t0 = time.perf_counter()
            run_id = f"run-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
            with st.spinner("Collecte et traitement en cours..."):
                trends = run(
                    keywords=keywords_list,
                    theme=st.session_state.cfg_theme,
                    urls=custom_urls_list or None,
                    source_types=st.session_state.cfg_source_types,
                    custom_url_type=st.session_state.cfg_custom_url_type,
                    social_platforms=st.session_state.cfg_social_platforms or None,
                )
            duration = round(time.perf_counter() - t0, 2)
            s_after = Storage()
            raw_after = s_after.load_raw()
            clean_after = s_after.load_clean()
            s_after.close()
            rejected_count = max(0, len(raw_after) - len(clean_after))
            st.session_state.run_history.insert(
                0,
                {
                    "Exécution": run_id,
                    "Début": datetime.now().strftime("%d/%m/%Y %H:%M"),
                    "Durée": f"{duration} s",
                    "Statut": "Succès",
                    "Enregistrés": len(clean_after),
                    "Rejetés": rejected_count,
                },
            )
            st.session_state.last_run_ok = True
            st.rerun()

    # 4 KPIs
    rejected_total = max(0, len(raw_docs) - len(clean_docs))
    k1, k2, k3, k4 = st.columns(4)
    k1.markdown(
        f'<div class="rm-kpi"><div class="rm-kpi-label">Thème actif</div><div class="rm-kpi-value">{st.session_state.cfg_theme}</div></div>',
        unsafe_allow_html=True,
    )
    k2.markdown(
        f'<div class="rm-kpi"><div class="rm-kpi-label">Documents bruts</div><div class="rm-kpi-value">{len(raw_docs)}</div></div>',
        unsafe_allow_html=True,
    )
    k3.markdown(
        f'<div class="rm-kpi"><div class="rm-kpi-label">Enregistrements extraits</div><div class="rm-kpi-value">{len(clean_docs)}</div></div>',
        unsafe_allow_html=True,
    )
    k4.markdown(
        f'<div class="rm-kpi"><div class="rm-kpi-label">Rejetés / filtrés</div><div class="rm-kpi-value" style="color:#C2410C">{rejected_total}</div></div>',
        unsafe_allow_html=True,
    )

    # Stepper 6 étapes
    dot_cls = "rm-dot-done" if st.session_state.last_run_ok or clean_docs else "rm-dot-idle"
    dot_txt = "✓" if (st.session_state.last_run_ok or clean_docs) else "•"
    pipeline_steps = [
        ("Exploration", f"{len(st.session_state.cfg_source_types)} types"),
        ("Extraction", f"{len(raw_docs)} bruts"),
        ("Nettoyage", f"{len(clean_docs)} valides"),
        ("Stockage", "SQLite OK"),
        ("Analyses", f"{len(keyword_trends(clean_docs))} mots-clés"),
        ("Alertes", "Prêt"),
    ]
    stepper_html = '<div class="rm-stepper">'
    for title, sub in pipeline_steps:
        stepper_html += (
            f'<div class="rm-step-item">'
            f'<span class="{dot_cls}">{dot_txt}</span>'
            f'<span style="font-size:13px;font-weight:600;color:#1F1B2E">{title}</span>'
            f'<span style="font-size:11px;color:#64748B">{sub}</span>'
            f'</div>'
        )
    stepper_html += "</div>"
    st.markdown(stepper_html, unsafe_allow_html=True)

    st.markdown("#### Historique des exécutions")
    if st.session_state.run_history:
        st.dataframe(st.session_state.run_history, use_container_width=True, hide_index=True)
    else:
        st.info("Aucune exécution lancée dans cette session. Cliquez sur « Collecter maintenant » pour démarrer.")
    st.markdown("</div>", unsafe_allow_html=True)

    # Section Qualité des données
    st.markdown('<div class="rm-card">', unsafe_allow_html=True)
    st.markdown("### Qualité des données")
    st.caption("Suivi des documents conservés, doublons supprimés et taux de validité.")
    validity = round((len(clean_docs) / len(raw_docs) * 100), 1) if raw_docs else 100.0
    q1, q2, q3 = st.columns(3)
    q1.markdown(
        f'<div class="rm-kpi"><div class="rm-kpi-label">Taux de validité</div><div class="rm-kpi-value" style="color:#15803D">{validity} %</div></div>',
        unsafe_allow_html=True,
    )
    q2.markdown(
        f'<div class="rm-kpi"><div class="rm-kpi-label">Doublons / filtrés</div><div class="rm-kpi-value">{rejected_total}</div></div>',
        unsafe_allow_html=True,
    )
    q3.markdown(
        f'<div class="rm-kpi"><div class="rm-kpi-label">Documents nettoyés</div><div class="rm-kpi-value">{len(clean_docs)}</div></div>',
        unsafe_allow_html=True,
    )
    st.markdown("</div>", unsafe_allow_html=True)

# ── ÉTAPE 4 : Analyser ───────────────────────────────────────────────────────
elif st.session_state.active_step == 4:
    st.markdown('<div class="rm-card">', unsafe_allow_html=True)
    st.subheader("Analyse & Tendances des mots-clés")
    trends = keyword_trends(clean_docs)
    if trends:
        st.bar_chart(trends)
    else:
        st.info("Aucune tendance disponible. Lancez une collecte d'abord.")

    st.subheader(f"Documents collectés ({len(clean_docs)})")
    for d in clean_docs:
        with st.expander(f"{d.title} ({d.source})"):
            st.write(f"**URL :** {d.url}")
            if d.keywords:
                st.caption(f"Mots-clés trouvés : {', '.join(d.keywords)}")
            st.write(d.content)
    st.markdown("</div>", unsafe_allow_html=True)

# ── ÉTAPE 5 : Rapporter ──────────────────────────────────────────────────────
elif st.session_state.active_step == 5:
    st.markdown('<div class="rm-card">', unsafe_allow_html=True)
    st.subheader("Rapports et Export CSV")
    if clean_docs:
        rows = [{"title": d.title, "source": d.source, "url": d.url, "keywords": ", ".join(d.keywords), "content": d.content} for d in clean_docs]
        st.dataframe(rows, use_container_width=True, hide_index=True)
        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=["title", "source", "url", "keywords", "content"])
        writer.writeheader()
        writer.writerows(rows)
        csv_data = buf.getvalue().encode("utf-8")
        st.download_button(
            "Télécharger les données (CSV)",
            data=csv_data,
            file_name="veille_concurrentielle.csv",
            mime="text/csv",
            type="primary",
        )
    else:
        st.info("Aucune donnée à exporter. Lancez une collecte dans l'onglet « 3. Collecter ».")
    st.markdown("</div>", unsafe_allow_html=True)
