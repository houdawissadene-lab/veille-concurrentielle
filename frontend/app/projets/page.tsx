"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import Card from "@/components/Card";
import { ApiError, getTemplates } from "@/lib/api";
import { STEPS, stepLock } from "@/lib/steps";
import type { ProjectTemplate } from "@/lib/types";
import { useVeille, type Project } from "@/lib/veille-context";

function errorText(e: unknown): string {
  return e instanceof ApiError ? e.message : "L'API ne répond pas. Vérifiez qu'elle est lancée.";
}

/** Page la plus avancée déjà ouverte pour ce projet, sans aller jusqu'au rapport. */
function firstPage(p: Project): string {
  return STEPS.filter((s) => s.id <= 4 && !stepLock(s.id, p, undefined)).at(-1)!.href;
}

export default function ProjetsPage() {
  const { projects } = useVeille();
  return (
    <>
      <Card>
        <h1>Projets</h1>
        <span className="muted">
          Chaque projet garde ses réglages, ses collectes, son analyse, ses alertes et ses rapports.
        </span>
        <div className="project-list">
          {projects.map((p) => (
            <ProjectRow key={p.id} project={p} />
          ))}
        </div>
      </Card>
      <Templates />
      <NewProject />
    </>
  );
}

function ProjectRow({ project: p }: { project: Project }) {
  const { projectId, selectProject, renameProject, deleteProject, isCollecting } = useVeille();
  const router = useRouter();
  const [mode, setMode] = useState<"view" | "rename" | "delete">("view");
  const [name, setName] = useState(p.name);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const active = p.id === projectId;

  const run = async (action: () => Promise<void>) => {
    setBusy(true);
    setError("");
    try {
      await action();
      setMode("view");
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="project" aria-label={p.name} data-active={active || undefined}>
      {mode === "rename" ? (
        <form
          style={{ display: "flex", flexWrap: "wrap", gap: 8 }}
          onSubmit={(e) => {
            e.preventDefault();
            run(() => renameProject(p.id, name));
          }}
        >
          <input aria-label="Nouveau nom" value={name} maxLength={80} autoFocus onChange={(e) => setName(e.target.value)} className="text-input" />
          <button type="submit" className="btn-secondary" disabled={busy || !name.trim()}>Enregistrer</button>
          <button type="button" className="btn-secondary" onClick={() => setMode("view")}>Annuler</button>
        </form>
      ) : (
        <h2 style={{ margin: 0, fontSize: 17 }}>
          {p.name} {active && <span className="pill-ok">Projet actif</span>}
        </h2>
      )}
      <div className="muted">
        <div>Mots-clés : {p.keywordsText || "à choisir"}</div>
        <div>Concurrents : {p.competitorsText || "aucun"}</div>
        <div>
          {p.documentCount} document(s) · {p.runs[0] ? `dernière collecte le ${p.runs[0].started_at}` : "aucune collecte"}
        </div>
      </div>
      {error && <div className="error-banner" role="alert">{error}</div>}
      {mode === "delete" ? (
        <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", gap: 8 }}>
          <span style={{ fontSize: 14 }}>
            Supprimer « {p.name} » et ses {p.documentCount} document(s) ? C&apos;est définitif.
          </span>
          <button type="button" className="btn-danger" disabled={busy} onClick={() => run(() => deleteProject(p.id))}>
            Supprimer définitivement
          </button>
          <button type="button" className="btn-secondary" onClick={() => setMode("view")}>Annuler</button>
        </div>
      ) : (
        mode === "view" && (
          <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
            <button
              type="button"
              className="btn-secondary"
              onClick={() => {
                selectProject(p.id);
                router.push(firstPage(p));
              }}
            >
              Ouvrir
            </button>
            <button
              type="button"
              className="btn-secondary"
              onClick={() => {
                selectProject(p.id);
                router.push("/configurer");
              }}
            >
              Configurer
            </button>
            <button
              type="button"
              className="btn-secondary"
              onClick={() => {
                setName(p.name);
                setMode("rename");
              }}
            >
              Renommer
            </button>
            <button type="button" className="btn-secondary" disabled={isCollecting} onClick={() => setMode("delete")}>
              Supprimer
            </button>
          </div>
        )
      )}
    </section>
  );
}

/** Projets prêts à l'emploi : recherches par domaine et premiers faits sourcés. */
function Templates() {
  const { projects, createFromTemplate } = useVeille();
  const router = useRouter();
  const [templates, setTemplates] = useState<ProjectTemplate[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    getTemplates().then(setTemplates, () => setTemplates([]));
  }, []);
  const available = templates.filter((t) => !projects.some((p) => p.name.toLowerCase() === t.name.toLowerCase()));
  if (!available.length) return null;

  return (
    <Card>
      <h2 className="title">Partir d&apos;un modèle</h2>
      {error && <div className="error-banner" role="alert">{error}</div>}
      {available.map((t) => (
        <section key={t.id} className="project" aria-label={t.name}>
          <h3 style={{ margin: 0, fontSize: 16 }}>{t.name}</h3>
          <span className="muted">{t.description}</span>
          <div>
            <button
              type="button"
              className="btn-primary"
              disabled={busy}
              onClick={async () => {
                setBusy(true);
                setError("");
                try {
                  await createFromTemplate(t.id);
                  router.push("/configurer");
                } catch (e) {
                  setError(errorText(e));
                  setBusy(false);
                }
              }}
            >
              Créer ce projet
            </button>
          </div>
        </section>
      ))}
    </Card>
  );
}

function NewProject() {
  const { createProject } = useVeille();
  const router = useRouter();
  const [name, setName] = useState("");
  const [keywords, setKeywords] = useState("");
  const [competitors, setCompetitors] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  return (
    <Card>
      <h2 className="title">Nouveau projet</h2>
      <form
        style={{ display: "flex", flexDirection: "column", gap: 14 }}
        onSubmit={async (e) => {
          e.preventDefault();
          setBusy(true);
          setError("");
          try {
            await createProject(name.trim(), keywords, competitors);
            router.push("/configurer");
          } catch (err) {
            setError(errorText(err));
            setBusy(false);
          }
        }}
      >
        <label className="field">
          Nom du projet
          <input value={name} maxLength={80} required placeholder="Par exemple : Baskets" onChange={(e) => setName(e.target.value)} />
        </label>
        <label className="field">
          Mots-clés (séparés par des virgules)
          <input value={keywords} placeholder="Par exemple : adidas samba, adidas" onChange={(e) => setKeywords(e.target.value)} />
        </label>
        <label className="field">
          Concurrents à repérer (séparés par des virgules, optionnel)
          <input value={competitors} placeholder="Par exemple : Nike, Puma" onChange={(e) => setCompetitors(e.target.value)} />
        </label>
        {error && <div className="error-banner" role="alert">{error}</div>}
        <div>
          <button type="submit" className="btn-primary" disabled={busy || !name.trim()}>
            Créer le projet
          </button>
        </div>
      </form>
    </Card>
  );
}
