"use client";

import { useState } from "react";

import { ApiError, postSuggestedDomains, splitList } from "@/lib/api";
import { LANGUAGES, type DomainSection, type Language, type SearchDomain, type Terms } from "@/lib/types";
import { useVeille } from "@/lib/veille-context";

const LANGUAGE_LABELS: Record<Language, string> = { fr: "Français", en: "Anglais", ar: "Arabe" };
const SECTION_LABELS: Record<DomainSection, string> = {
  "": "Selon le nom du domaine", marche: "2. Vue du marché", concurrents: "3. Concurrents",
  technologie: "5. Technologie et innovation", clients: "6. Clients et médias", reglementation: "7. Risques",
};
/** Pays proposés pour l'édition de Google News. */
const COUNTRIES: Record<string, string> = {
  MA: "Maroc", DZ: "Algérie", TN: "Tunisie", EG: "Égypte", SA: "Arabie saoudite", AE: "Émirats arabes unis",
  SN: "Sénégal", CI: "Côte d'Ivoire", FR: "France", BE: "Belgique", CH: "Suisse", CA: "Canada", GB: "Royaume-Uni", US: "États-Unis",
};
const PERIODS = [30, 90, 180, 365];

/** Recherches par domaine : une recherche Google News par domaine et par langue renseignée. */
export default function DomainEditor() {
  const { projectId, domains, setDomains, geography, setGeography, periodDays, setPeriodDays, country, setCountry } = useVeille();
  const change = (index: number, patch: Partial<SearchDomain>) =>
    setDomains(domains.map((d, i) => (i === index ? { ...d, ...patch } : d)));
  const searches = domains.reduce((n, d) => n + LANGUAGES.filter((l) => d.terms[l]?.length).length + (d.use_arxiv && d.terms.en?.length ? 1 : 0), 0);

  const add = () => {
    let n = domains.length + 1;
    while (domains.some((d) => d.name === `Domaine ${n}`)) n += 1;
    setDomains([...domains, { name: `Domaine ${n}`, terms: {}, context: {}, use_geography: true, use_arxiv: false, section: "" }]);
  };

  return (
    <section style={{ display: "flex", flexDirection: "column", gap: 12 }} aria-label="Recherches par domaine">
      <h2 style={{ margin: 0, fontSize: 16 }}>Recherches par domaine</h2>
      <span className="muted">
        Un article est cherché s&apos;il cite un des mots, un mot du contexte et le pays.
        {domains.length > 0 && ` ${searches} recherche(s) par collecte, espacées de quelques secondes.`}
      </span>
      {domains.length > 0 && (
        <div style={{ display: "flex", flexWrap: "wrap", gap: 16, alignItems: "flex-end" }}>
          <label className="field">
            Période
            <select value={periodDays} onChange={(e) => setPeriodDays(Number(e.target.value))}>
              {Array.from(new Set([...PERIODS, periodDays])).sort((a, b) => a - b).map((p) => (
                <option key={p} value={p}>{p} derniers jours</option>
              ))}
            </select>
          </label>
          <label className="field">
            Édition de Google News
            <select value={country} onChange={(e) => setCountry(e.target.value)}>
              {Object.entries({ [country]: country, ...COUNTRIES }).map(([code, name]) => <option key={code} value={code}>{name}</option>)}
            </select>
          </label>
          <TermInputs key={projectId} label="Nom du pays" terms={geography} onChange={setGeography} />
        </div>
      )}
      {domains.length === 0 && <Starter key={projectId} />}
      {domains.map((domain, index) => (
        // La clé garde la saisie en place quand un autre domaine change.
        <details key={`${projectId}-${index}-${domains.length}`} className="project">
          <summary style={{ cursor: "pointer", fontWeight: 600 }}>
            {domain.name}{" "}
            <span className="muted" style={{ fontWeight: 400 }}>
              {LANGUAGES.filter((l) => domain.terms[l]?.length).map((l) => LANGUAGE_LABELS[l].toLowerCase()).join(", ") || "aucun mot"}
            </span>
          </summary>
          <div style={{ display: "flex", flexDirection: "column", gap: 12, marginTop: 12 }}>
            <label className="field">
              Nom du domaine
              <input
                defaultValue={domain.name}
                maxLength={60}
                onBlur={(e) => {
                  const name = e.target.value.trim();
                  const taken = domains.some((d, i) => i !== index && d.name.toLowerCase() === name.toLowerCase());
                  if (!name || taken) e.target.value = domain.name;
                  else if (name !== domain.name) change(index, { name });
                }}
              />
            </label>
            <TermInputs label="Mots cherchés" terms={domain.terms} onChange={(terms) => change(index, { terms })} />
            <TermInputs label="Contexte (optionnel)" terms={domain.context} onChange={(context) => change(index, { context })} />
            <label style={{ display: "flex", alignItems: "center", gap: 6, fontSize: 13 }}>
              <input type="checkbox" checked={domain.use_geography} onChange={(e) => change(index, { use_geography: e.target.checked })} />
              Limiter au pays
            </label>
            <label style={{ display: "flex", alignItems: "center", gap: 6, fontSize: 13 }}>
              <input type="checkbox" checked={domain.use_arxiv ?? false} onChange={(e) => change(index, { use_arxiv: e.target.checked })} />
              Chercher aussi les publications scientifiques sur arXiv (mots anglais, sans limite de pays ni de période)
            </label>
            <label className="field">
              Partie du rapport
              <select value={domain.section ?? ""} onChange={(e) => change(index, { section: e.target.value as DomainSection })}>
                {Object.entries(SECTION_LABELS).map(([id, label]) => <option key={id} value={id}>{label}</option>)}
              </select>
            </label>
            <div>
              <button type="button" className="btn-secondary" onClick={() => setDomains(domains.filter((_, i) => i !== index))}>
                Retirer ce domaine
              </button>
            </div>
          </div>
        </details>
      ))}
      <div>
        <button type="button" className="btn-secondary" disabled={domains.length >= 15} onClick={add}>
          Ajouter un domaine
        </button>
      </div>
    </section>
  );
}

/** Premier jeu de domaines : quelques mots sur le marché suffisent, tout reste modifiable ensuite. */
function Starter() {
  const { keywordsText, competitorsText, setDomains } = useVeille();
  const [market, setMarket] = useState<Terms>({ fr: splitList(keywordsText, ",") });
  const [error, setError] = useState("");
  return (
    <div className="project">
      <strong>Préparer les recherches pour votre marché</strong>
      <span className="muted">
        Donnez les mots qui décrivent le marché. L&apos;application prépare sept domaines : marché, concurrents, technologie,
        innovation, clients, distribution et réglementation. Relisez-les ensuite. Une langue laissée vide n&apos;est pas utilisée.
      </span>
      <TermInputs label="Mots du marché" terms={market} onChange={setMarket} />
      {error && <div className="error-banner" role="alert">{error}</div>}
      <div>
        <button type="button" className="btn-primary" onClick={async () => {
          setError("");
          try {
            setDomains(await postSuggestedDomains(market, splitList(competitorsText, ",")));
          } catch (e) {
            setError(e instanceof ApiError ? e.message : "L'API ne répond pas. Vérifiez qu'elle est lancée.");
          }
        }}>
          Préparer les domaines
        </button>
      </div>
    </div>
  );
}

/** Une liste de mots par langue, enregistrée quand on quitte le champ. */
function TermInputs({ label, terms, onChange }: { label: string; terms: Terms; onChange: (t: Terms) => void }) {
  return (
    <fieldset style={{ border: "none", display: "flex", flexWrap: "wrap", gap: 12, flex: 1 }}>
      <legend style={{ fontSize: 13, marginBottom: 4 }}>{label}, séparés par des virgules</legend>
      {LANGUAGES.map((l) => (
        <label key={l} className="field" style={{ flex: "1 1 200px" }}>
          {LANGUAGE_LABELS[l]}
          <input
            dir={l === "ar" ? "rtl" : undefined}
            lang={l}
            defaultValue={(terms[l] ?? []).join(l === "ar" ? "، " : ", ")}
            onBlur={(e) => {
              const words = splitList(e.target.value, /[,،]/);
              if (words.join("\n") !== (terms[l] ?? []).join("\n")) onChange({ ...terms, [l]: words });
            }}
          />
        </label>
      ))}
    </fieldset>
  );
}
