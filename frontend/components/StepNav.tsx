"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { STEPS } from "@/lib/steps";
import { useVeille } from "@/lib/veille-context";

/** Pages remplies à la main, accessibles à tout moment. */
const SIDE_PAGES = [
  { href: "/faits", label: "Faits sourcés" },
  { href: "/opportunites", label: "Opportunités" },
  { href: "/agents", label: "Agents IA" },
];

/** Barre du parcours : une étape reste bloquée tant que la précédente n'est pas faite. */
export default function StepNav() {
  const pathname = usePathname();
  const { projectId, lockOf } = useVeille();
  const active = STEPS.find((s) => pathname.startsWith(s.href))?.id ?? 0;

  return (
    <nav aria-label="Parcours de veille" style={{ background: "#FFFFFF", borderBottom: "1px solid #E7E3DA", padding: "12px 32px" }}>
      <ol style={{ listStyle: "none", margin: "0 auto", padding: 0, maxWidth: 1136, display: "flex", flexWrap: "wrap", alignItems: "center", gap: 6 }}>
        {STEPS.map((s, idx) => {
          const isCurrent = active === s.id;
          const isDone = s.id < active;
          const lock = projectId ? lockOf(s.id) : null;
          const locked = s.id > 1 && (!projectId || lock !== null);
          return (
            <li key={s.id} style={{ display: "flex", alignItems: "center", gap: 6 }}>
              <StepLink
                href={s.href}
                current={isCurrent}
                locked={locked}
                reason={lock?.reason}
                style={{
                  background: isCurrent ? "#1F1B2E" : "transparent",
                  color: isCurrent ? "#FFFFFF" : isDone ? "#1F1B2E" : "#6B6578",
                  fontWeight: isCurrent ? 600 : 400,
                  textDecoration: "none",
                  fontSize: 14,
                  padding: "9px 16px 9px 9px",
                  borderRadius: 999,
                  display: "inline-flex",
                  alignItems: "center",
                  gap: 10,
                  minHeight: 44,
                  opacity: locked && !isCurrent ? 0.5 : 1,
                  cursor: locked ? "not-allowed" : "pointer",
                }}
              >
                <span
                  style={{
                    background: isCurrent ? "#FFFFFF" : isDone ? "#E2DBFA" : "transparent",
                    color: isCurrent ? "#1F1B2E" : isDone ? "#3A2399" : "#6B6578",
                    border: !isCurrent && !isDone ? "1px solid #CFC9DA" : "none",
                    width: 26,
                    height: 26,
                    borderRadius: 999,
                    display: "inline-flex",
                    alignItems: "center",
                    justifyContent: "center",
                    fontSize: 12,
                    fontWeight: 700,
                  }}
                >
                  {s.id}
                </span>
                {s.label}
              </StepLink>
              {idx < STEPS.length - 1 && <span aria-hidden="true" style={{ width: 28, height: 1, background: "#CFC9DA" }} />}
            </li>
          );
        })}
        <li style={{ marginLeft: "auto", display: "flex", gap: 8 }}>
          {SIDE_PAGES.map(({ href, label }) => (
            <Link key={href} href={href} className="btn-secondary" aria-current={pathname.startsWith(href) ? "page" : undefined} style={{ textDecoration: "none" }}>
              {label}
            </Link>
          ))}
        </li>
      </ol>
    </nav>
  );
}

type StepLinkProps = {
  href: string;
  current: boolean;
  locked: boolean;
  reason?: string;
  style: React.CSSProperties;
  children: React.ReactNode;
};

/** Lien vers une étape, ou simple texte si elle est bloquée. */
function StepLink({ href, current, locked, reason, style, children }: StepLinkProps) {
  const ariaCurrent = current ? "step" : undefined;
  return locked ? (
    <span aria-disabled="true" aria-current={ariaCurrent} title={reason} style={style}>{children}</span>
  ) : (
    <Link href={href} aria-current={ariaCurrent} style={style}>{children}</Link>
  );
}
