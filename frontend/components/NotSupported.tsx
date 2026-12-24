/** Petite étiquette pour un réglage que le pipeline ne prend pas encore en compte. */
export default function NotSupported({ what = "Pas encore pris en charge par le pipeline" }: { what?: string }) {
  return (
    <span className="not-supported" title={what}>
      {what}
    </span>
  );
}
