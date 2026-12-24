"use client";

import { useEffect, useState } from "react";

import Card from "@/components/Card";
import Notice from "@/components/Notice";
import { ApiError, getReportSettings, putReportSettings, splitList } from "@/lib/api";
import type { ReportFeature, ReportSettings } from "@/lib/types";

const NEW_FEATURE: ReportFeature = { label: "", metric: "", unit: "", price_ratio: false, not_comparable: "" };

/** Ce qui change d'un marché à l'autre dans le rapport en 10 parties. */
export default function ReportSettingsCard({ projectId }: { projectId: string }) {
  const [settings, setSettings] = useState<ReportSettings | null>(null);
  // Une ligne par préoccupation, « Livraison : livraison, retard » : le texte reste libre pendant la frappe.
  const [topics, setTopics] = useState("");
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    let cancelled = false;
    getReportSettings(projectId)
      .then((s) => {
        if (cancelled) return;
        setSettings(s);
        setTopics(s.customer_topics.map((t) => `${t.name} : ${t.words.join(", ")}`).join("\n"));
      })
      .catch(() => !cancelled && setError("Les réglages du rapport n'ont pas pu être lus."));
    return () => {
      cancelled = true;
    };
  }, [projectId]);

  if (!settings) return error ? <Card><div className="error-banner" role="alert">{error}</div></Card> : null;

  const edit = (patch: Partial<ReportSettings>) => {
    setSaved(false);
    setSettings({ ...settings, ...patch });
  };
  const editFeature = (index: number, patch: Partial<ReportFeature>) =>
    edit({ features: settings.features.map((f, i) => (i === index ? { ...f, ...patch } : f)) });

  const save = async () => {
    setError("");
    setSaved(false);
    const customer_topics = splitList(topics, "\n").map((line) => {
      const [name, ...words] = line.split(":");
      return { name: name.trim(), words: splitList(words.join(":"), ",") };
    });
    if (customer_topics.some((t) => !t.name || !t.words.length)) {
      setError("Écrivez chaque préoccupation sous la forme « Nom : mot, mot ».");
      return;
    }
    if (settings.features.some((f) => !f.label.trim() || !f.metric.trim())) {
      setError("Chaque caractéristique doit avoir un titre et un début de mesure.");
      return;
    }
    try {
      setSettings(await putReportSettings(projectId, { ...settings, customer_topics }));
      setSaved(true);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "L'API ne répond pas. Vérifiez qu'elle est lancée.");
    }
  };

  return (
    <Card>
      <h2 className="title">Rapport de ce marché</h2>
      <span className="muted">
        Tout est optionnel. Sans réglage, le rapport compare les caractéristiques les plus présentes dans vos faits.
      </span>
      <h3 style={{ margin: 0, fontSize: 15 }}>Caractéristiques des produits à comparer</h3>
      {settings.features.map((f, i) => (
        <div key={i} className="project">
          <div className="fact-form">
            <label className="field">Titre de la colonne
              <input value={f.label} maxLength={40} placeholder="Poids" onChange={(e) => editFeature(i, { label: e.target.value })} />
            </label>
            <label className="field">La mesure commence par
              <input value={f.metric} maxLength={80} placeholder="poids" onChange={(e) => editFeature(i, { metric: e.target.value })} />
            </label>
            <label className="field">Unité (optionnel)
              <input value={f.unit} maxLength={30} placeholder="g" onChange={(e) => editFeature(i, { unit: e.target.value })} />
            </label>
            <label className="field">Ne pas comparer si la mesure contient (optionnel)
              <input value={f.not_comparable} maxLength={40} onChange={(e) => editFeature(i, { not_comparable: e.target.value })} />
            </label>
          </div>
          <div style={{ display: "flex", flexWrap: "wrap", gap: 16, alignItems: "center" }}>
            <label style={{ display: "flex", alignItems: "center", gap: 6, fontSize: 13 }}>
              <input type="checkbox" checked={f.price_ratio} onChange={(e) => editFeature(i, { price_ratio: e.target.checked })} />
              Calculer aussi le prix par unité
            </label>
            <button type="button" className="btn-secondary" onClick={() => edit({ features: settings.features.filter((_, j) => j !== i) })}>Retirer</button>
          </div>
        </div>
      ))}
      <div>
        <button type="button" className="btn-secondary" disabled={settings.features.length >= 6}
          onClick={() => edit({ features: [...settings.features, NEW_FEATURE] })}>Ajouter une caractéristique</button>
      </div>
      <label className="field">
        Mesure des ventes par marque
        <input value={settings.sales_metric} maxLength={80} onChange={(e) => edit({ sales_metric: e.target.value })} />
      </label>
      <label className="field">
        Préoccupations des clients à repérer dans les titres (une par ligne, « Livraison : livraison, retard »)
        <textarea rows={3} value={topics} onChange={(e) => { setSaved(false); setTopics(e.target.value); }} />
      </label>
      <label className="field">
        Données cherchées mais introuvables, à signaler dans le rapport (une par ligne)
        <textarea rows={2} value={settings.missing_data.join("\n")} onChange={(e) => edit({ missing_data: e.target.value.split("\n") })} />
      </label>
      <label className="field">
        Limites propres à ce marché (une par ligne)
        <textarea rows={2} value={settings.limits.join("\n")} onChange={(e) => edit({ limits: e.target.value.split("\n") })} />
      </label>
      {error && <div className="error-banner" role="alert">{error}</div>}
      {saved && <Notice>Réglages du rapport enregistrés.</Notice>}
      <div><button type="button" className="btn-primary" onClick={save}>Enregistrer les réglages du rapport</button></div>
    </Card>
  );
}
