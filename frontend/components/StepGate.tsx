"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import Card from "@/components/Card";
import Notice from "@/components/Notice";
import { STEPS } from "@/lib/steps";
import { useVeille } from "@/lib/veille-context";

/** Remplace la page par une explication quand l'étape précédente n'est pas faite (adresse tapée à la main, cloche…). */
export default function StepGate({ children }: { children: React.ReactNode }) {
  const { projectId, project, lockOf } = useVeille();
  const pathname = usePathname();
  const step = STEPS.find((s) => pathname.startsWith(s.href));

  if (!step || step.id === 1) return children;
  if (!projectId) return <p className="muted">Chargement du projet…</p>;
  const lock = lockOf(step.id);
  if (!lock) return children;

  return (
    <Card>
      <h1>{step.label} — {project}</h1>
      <Notice action={<Link href={lock.href} className="btn-primary">{lock.action}</Link>}>{lock.reason}</Notice>
    </Card>
  );
}
