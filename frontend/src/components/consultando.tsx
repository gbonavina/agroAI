/** Aparece enquanto a resposta não chega. */
export function Consultando() {
  return (
    <span className="consultando inline-flex h-5 items-center gap-1" aria-hidden="true">
      {[0, 1, 2].map((i) => (
        <span key={i} className="h-4 w-1.5 -skew-x-12 rounded-[1px] bg-mata" />
      ))}
    </span>
  );
}
