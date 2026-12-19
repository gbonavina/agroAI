import type { Cultura } from "@/lib/tipos";
import { cn } from "@/lib/utils";

const folha = (x: number, y: number, dx: number, dy: number, cor: string, chave?: number) => (
  <path
    key={chave}
    d={`M${x} ${y}Q${x + dx * 0.4} ${y + dy * 1.5} ${x + dx} ${y + dy}Q${x + dx * 0.6} ${y + dy * 0.2} ${x} ${y}Z`}
    fill={cor}
  />
);

/** Desenho da cultura adulta numa caixa de 60 x 100, com o pé em (30, 100). */
export function Planta({ cultura }: { cultura: Cultura }) {
  switch (cultura) {
    case "milho":
      return (
        <>
          <path d="M30 100V14" stroke="#4e9a35" strokeWidth="4" strokeLinecap="round" />
          {[84, 68, 52, 36].map((y, i) => [folha(30, y, 26, -14, "#5fb13f", y), folha(30, y - 7, -26, -14, "#4a9634", y + i + 1)])}
          <rect x="31" y="44" width="10" height="21" rx="5" fill="#ffcf33" transform="rotate(16 36 54)" />
          <path d="M30 16 24 2M30 16V0M30 16 36 2" stroke="#e3c15a" strokeWidth="2.5" strokeLinecap="round" />
        </>
      );
    case "cana":
      return (
        <>
          {[22, 30, 38].map((x, i) => (
            <path key={x} d={`M${x} 100V${24 - (i % 2) * 8}`} stroke={i % 2 ? "#8fbf52" : "#74a843"} strokeWidth="5" strokeDasharray="13 1.5" />
          ))}
          {folha(22, 26, -20, -16, "#3f9d63", 1)}
          {folha(30, 18, 24, -14, "#58b877", 2)}
          {folha(30, 18, -16, -16, "#58b877", 3)}
          {folha(38, 26, 20, -18, "#3f9d63", 4)}
          {folha(22, 46, -18, -8, "#4aab6c", 5)}
          {folha(38, 46, 18, -8, "#4aab6c", 6)}
        </>
      );
    case "soja":
      return (
        <>
          <path d="M30 100V42M30 82 16 64M30 74 45 58" stroke="#4f8b2f" strokeWidth="3.5" strokeLinecap="round" fill="none" />
          {[[30, 38], [16, 60], [46, 54], [22, 48], [39, 70], [21, 76]].map(([x, y], i) => (
            <ellipse key={i} cx={x} cy={y} rx="11" ry="8.5" fill={i % 2 ? "#7cbb45" : "#65a638"} />
          ))}
          {[[26, 64], [37, 56], [33, 80]].map(([x, y], i) => (
            <rect key={i} x={x} y={y} width="4.5" height="13" rx="2.2" fill="#d6dd7a" transform={`rotate(${i * 18 - 14} ${x} ${y})`} />
          ))}
        </>
      );
    default: {
      // café e laranja: arbustos com frutos
      const cafe = cultura === "cafe";
      const frutos = [[18, 50], [32, 38], [44, 52], [26, 62], [40, 66], [16, 66]];
      return (
        <>
          <path d="M30 100V60" stroke="#80603c" strokeWidth="5" strokeLinecap="round" />
          {[[30, 36, 18], [17, 54, 15], [43, 54, 15], [30, 62, 17]].map(([x, y, r], i) => (
            <circle key={i} cx={x} cy={y} r={r} fill={cafe ? (i % 2 ? "#2f7d45" : "#256b3a") : i % 2 ? "#4c9f45" : "#3f8f3c"} />
          ))}
          {frutos.map(([x, y], i) => (
            <circle key={i} cx={x} cy={y} r={cafe ? 3.2 : 5} fill={cafe ? "#e23b3b" : "#ff9420"} />
          ))}
        </>
      );
    }
  }
}

export function PlantaIcone({ cultura, className }: { cultura: Cultura; className?: string }) {
  return (
    <svg viewBox="0 -4 60 106" className={cn("w-auto shrink-0", className)} aria-hidden="true">
      <Planta cultura={cultura} />
    </svg>
  );
}

/** Três brotos em onda: aparece enquanto a resposta não chega. */
export function Brotando() {
  return (
    <svg viewBox="0 0 44 20" className="h-5 w-11" aria-hidden="true">
      {[0, 1, 2].map((i) => (
        <g key={i} transform={`translate(${8 + i * 14} 20)`}>
          <g className="animate-bounce" style={{ animationDelay: `${i * 150}ms` }}>
            <path d="M0 0V-9" stroke="var(--mata)" strokeWidth="2" strokeLinecap="round" />
            <path d="M0-8Q-6-9-6-14Q0-14 0-8ZM0-8Q6-9 6-14Q0-14 0-8Z" fill="var(--soja)" />
          </g>
        </g>
      ))}
    </svg>
  );
}
