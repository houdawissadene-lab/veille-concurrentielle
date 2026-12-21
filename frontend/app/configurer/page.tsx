"use client";

import Link from "next/link";

import Card from "@/components/Card";
import NotSupported from "@/components/NotSupported";
import Notice from "@/components/Notice";
import { useVeille } from "@/lib/veille-context";

const THEMES = ["Innovation produit", "Stratégie de prix", "Tendances du marché"];
const SOURCE_TYPES = ["rss", "html", "social_api"];
const SOCIAL_PLATFORMS = ["Reddit", "Mastodon", "Bluesky"];

export default function ConfigurerPage() {
  const v = useVeille();
  const supported = v.sourcesInfo?.supported;
  // Tant que l'API ne répond pas, on n'affiche aucun avertissement.
  const typeSupported = (t: string) => !supported || supported.source_types.includes(t);

  return (
    <Card>
      <h1>Configurer la veille</h1>
      {supported && (
        <Notice>
          Aujourd&apos;hui, une collecte lit les flux RSS de la liste des sources du projet et repère vos mots-clés dans
          les articles. Les réglages marqués « pas encore pris en charge » sont gardés ici mais ignorés par le pipeline.
        </Notice>
      )}
      <label className="field">
        <span>
          Objectif {supported && !supported.goal_and_theme && <NotSupported what="Affiché seulement" />}
        </span>
        <input value={v.goal} onChange={(e) => v.setGoal(e.target.value)} />
      </label>
      <label className="field">
        <span>
          Thème de recherche {supported && !supported.goal_and_theme && <NotSupported what="Affiché seulement" />}
        </span>
        <select value={v.theme} onChange={(e) => v.setTheme(e.target.value)}>
          {THEMES.map((t) => (
            <option key={t}>{t}</option>
          ))}
        </select>
      </label>
      <label className="field">
        Mots-clés (séparés par des virgules)
        <input value={v.keywordsText} onChange={(e) => v.setKeywordsText(e.target.value)} />
      </label>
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
          <legend>
            APIs réseaux sociaux {supported && !supported.social_platforms && <NotSupported />}
          </legend>
          <div style={{ display: "flex", gap: 16, marginTop: 6 }}>
            {SOCIAL_PLATFORMS.map((p) => (
              <label key={p} style={{ display: "flex", alignItems: "center", gap: 6 }}>
                <input type="checkbox" checked={v.socialPlatforms.includes(p)} onChange={() => v.toggleSocial(p)} />
                {p}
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
        <span>
          URLs personnalisées (une par ligne, optionnel){" "}
          {supported && !supported.custom_urls && <NotSupported />}
        </span>
        <textarea rows={3} value={v.urlsInput} onChange={(e) => v.setUrlsInput(e.target.value)} />
      </label>
      <div>
        <Link href="/collecter" className="btn-primary">
          Aller à la collecte →
        </Link>
      </div>
    </Card>
  );
}
