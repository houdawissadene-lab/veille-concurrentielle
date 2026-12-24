"use client";

import { useVeille } from "@/lib/veille-context";

export default function ErrorBanner() {
  const { errorMsg } = useVeille();
  if (!errorMsg) return null;
  return (
    <div className="error-banner" role="alert">
      {errorMsg}
    </div>
  );
}
