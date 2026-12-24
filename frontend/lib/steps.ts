import { splitList } from "./api";
import type { Project } from "./veille-context";

/** Étapes du parcours : chacune s'ouvre quand la précédente est faite dans le projet actif. */
export const STEPS = [
  { id: 1, label: "Projets", href: "/projets" },
  { id: 2, label: "Configurer", href: "/configurer" },
  { id: 3, label: "Collecter", href: "/collecter" },
  { id: 4, label: "Analyser", href: "/analyser" },
  { id: 5, label: "Rapporter", href: "/rapporter" },
];

/** Étape à faire avant de continuer, avec son explication. */
export type Lock = { reason: string; href: string; action: string };

function sameTerms(a: string[], b: string[]): boolean {
  const key = (list: string[]) => Array.from(new Set(list.map((t) => t.toLowerCase()))).sort().join("\n");
  return key(a) === key(b);
}

/** Dernière collecte réussie, si elle correspond aux mots-clés et concurrents actuels du projet. */
export function currentRunId(project: Project): string | null {
  const run = project.runs.find((r) => r.status === "Succès");
  if (!run) return null;
  // Les collectes faites avant les projets n'ont pas gardé leurs réglages.
  const same =
    (!run.keywords || sameTerms(run.keywords, splitList(project.keywordsText, ","))) &&
    (!run.competitors || sameTerms(run.competitors, splitList(project.competitorsText, ",")));
  return same ? run.id : null;
}

/** Ce qui bloque une étape, ou null si elle est ouverte. Revenir en arrière est toujours possible. */
export function stepLock(step: number, project: Project, analysedRunId: string | undefined): Lock | null {
  if (step >= 3 && (!splitList(project.keywordsText, ",").length || !project.sourceTypes.length)) {
    return {
      reason: "Choisissez d'abord au moins un mot-clé et un type de source pour ce projet.",
      href: "/configurer",
      action: "Configurer le projet",
    };
  }
  const runId = currentRunId(project);
  if (step >= 4 && !runId) {
    return {
      reason: project.runs.length
        ? "Les mots-clés ou les concurrents ont changé, ou la dernière collecte a échoué : relancez une collecte."
        : "Lancez d'abord une collecte pour ce projet.",
      href: "/collecter",
      action: "Aller à la collecte",
    };
  }
  if (step >= 5 && analysedRunId !== runId) {
    return { reason: "Consultez d'abord l'analyse de la dernière collecte.", href: "/analyser", action: "Voir l'analyse" };
  }
  return null;
}
