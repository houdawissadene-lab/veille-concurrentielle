"use client";

import Link from "next/link";

import Card from "@/components/Card";
import DomainEditor from "@/components/DomainEditor";
import NotSupported from "@/components/NotSupported";
import Notice from "@/components/Notice";
import ReportSettingsCard from "@/components/ReportSettingsCard";
import { useVeille } from "@/lib/veille-context";

const THEMES = ["Innovation produit", "Stratégie de prix", "Tendances du marché"];
const SOURCE_TYPES = ["rss", "html", "social_api"];
const SOCIAL_PLATFORMS = ["Reddit", "Mastodon", "Bluesky"];

export default function ConfigurerPage() {
  const v = useVeille();
  const lock = v.lockOf(3);
  const supported = v.sourcesInfo?.supported;
  // Tant que l'API ne répond pas, on n'affiche aucun avertissement.
  const typeSupported = (t: string) => !supported || supported.source_types.includes(t);

  const unavailable = supported?.unavailable_platforms ?? {};

  return (
    <>
    <Card>
      <h1>Configurer — {v.project}</h1>
      <span className="muted">Ces réglages sont propres à ce projet et enregistrés automatiquement.</span>
      <Notice>
        Avec « rss » coché, une collecte cherche vos mots-clés et vos concurrents dans GDELT et dans les flux de médias du
        projet (data/medias.json), en plus des sources déclarées. Google News prend le relais si GDELT ne répond pas ou
        trouve trop peu d&apos;articles. Les recherches par domaine, plus bas, passent toujours par Google News. L&apos;objectif et le thème sont seulement affichés.
      </Notice>
      <label className="field">
        Objectif
        <input value={v.goal} onChange={(e) => v.setGoal(e.target.value)} />
      </label>
      <label className="field">
        Thème de recherche
        <select value={v.theme} onChange={(e) => v.setTheme(e.target.value)}>
          {THEMES.map((t) => (
            <option key={t}>{t}</option>
          ))}
        </select>
      </label>
      <label className="field">
        Mots-clés (séparés par des virgules)
        <input value={v.keywordsText} placeholder="Par exemple : adidas samba, adidas" onChange={(e) => v.setKeywordsText(e.target.value)} />
      </label>
      <label className="field">
        Concurrents à repérer (séparés par des virgules, optionnel)
        <input
          value={v.competitorsText}
          placeholder="Par exemple : Nike, Puma"
          onChange={(e) => v.setCompetitorsText(e.target.value)}
        />
      </label>
      <DomainEditor />
      <fieldset className="field" style={{ border: "none" }}>
        <legend>Types de sources à activer</legend>
        <div style={{ display: "flex", flexWrap: "wrap", gap: 16, marginTop: 6 }}>
          {SOURCE_TYPES.map((t) => (
            <label key={t} style={{ display: "flex", alignItems: "center", gap: 6 }}>
              <input type="checkbox" checked={v.sourceTypes.includes(t)} onChange={() => v.toggleSourceType(t)} />
              {t}
              {!typeSupported(t) && <NotSupported />}
            </label>
          ))}
        </div>
      </fieldset>
      {v.sourceTypes.includes("social_api") && (
        <fieldset className="field" style={{ border: "none" }}>
          <legend>APIs réseaux sociaux</legend>
          <div style={{ display: "flex", flexWrap: "wrap", gap: 16, marginTop: 6 }}>
            {SOCIAL_PLATFORMS.map((p) => (
              <label key={p} style={{ display: "flex", alignItems: "center", gap: 6 }}>
                <input type="checkbox" checked={v.socialPlatforms.includes(p)} onChange={() => v.toggleSocial(p)} />
                {p}
                {unavailable[p] && <NotSupported what={unavailable[p]} />}
              </label>
            ))}
          </div>
        </fieldset>
      )}
      <div style={{ display: "flex", gap: 16, fontSize: 13 }}>
        <span>Type des URLs personnalisées :</span>
        {(["html", "rss"] as const).map((t) => (
          <label key={t} style={{ display: "flex", alignItems: "center", gap: 4 }}>
            <input type="radio" name="url-type" checked={v.customUrlType === t} onChange={() => v.setCustomUrlType(t)} /> {t}
          </label>
        ))}
      </div>
      <label className="field">
        URLs personnalisées (une par ligne, optionnel)
        <textarea rows={3} value={v.urlsInput} onChange={(e) => v.setUrlsInput(e.target.value)} />
      </label>
      <div>
        {lock ? (
          <span className="muted">{lock.reason}</span>
        ) : (
          <Link href="/collecter" className="btn-primary">
            Aller à la collecte →
          </Link>
        )}
      </div>
    </Card>
    {v.projectId && <ReportSettingsCard key={v.projectId} projectId={v.projectId} />}
    </>
  );
}
