/** Bandeau d'information : explique pourquoi un bloc est masqué. */
export default function Notice({ children, action }: { children: React.ReactNode; action?: React.ReactNode }) {
  return (
    <div className="notice" role="status">
      <span aria-hidden="true" style={{ fontWeight: 700 }}>i</span>
      <span style={{ flex: 1 }}>{children}</span>
      {action}
    </div>
  );
}
