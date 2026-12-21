export default function Card({ children, id }: { children: React.ReactNode; id?: string }) {
  return (
    <section id={id} className="card">
      {children}
    </section>
  );
}
