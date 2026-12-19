import { lerData } from "@/lib/datas";
import { faseDa, resumoDa } from "@/lib/safra";
import { CULTURAS, type Cultura, type Safra } from "@/lib/tipos";
import { cn } from "@/lib/utils";

export const FUNDO_CULTURA: Record<Cultura, string> = {
  soja: "bg-soja",
  milho: "bg-milho",
  cafe: "bg-cafe",
  cana: "bg-cana",
  laranja: "bg-laranja",
};

type SafraCalendario = Pick<Safra, "id" | "crop" | "planting_date" | "expected_harvest_date" | "harvest_date">;
export type LinhaCalendario = { id: number; nome: string; detalhe: string; safras: SafraCalendario[] };

const MESES_ANTES = 7;
const MESES = 16;

/** Uma linha por talhão e uma barra por safra, do plantio à colheita. */
export function CalendarioSafras({
  linhas,
  hoje,
  base: dataBase = hoje,
  selecionada,
  aoSelecionar,
}: {
  linhas: LinhaCalendario[];
  hoje: string;
  /** data que fixa os meses mostrados; por padrão, hoje */
  base?: string;
  selecionada?: number | null;
  aoSelecionar?: (id: number) => void;
}) {
  const base = lerData(dataBase);
  const mes = (i: number) => new Date(Date.UTC(base.getUTCFullYear(), base.getUTCMonth() - MESES_ANTES + i, 1));
  const inicio = mes(0).getTime();
  const largura = mes(MESES).getTime() - inicio;
  const posicao = (iso: string) => ((lerData(iso).getTime() - inicio) / largura) * 100;
  const limitar = (n: number) => Math.min(100, Math.max(0, n));

  return (
    <div className="overflow-x-auto">
      <div className="grid min-w-[52rem] grid-cols-[8rem_1fr] sm:grid-cols-[11rem_1fr]">
        <div />
        <div className="relative h-11 text-sm leading-tight text-muted-foreground">
          {Array.from({ length: MESES }, (_, i) => {
            const d = mes(i);
            return (
              <span key={i} className="absolute top-0" style={{ left: `${((d.getTime() - inicio) / largura) * 100}%` }}>
                {d.toLocaleDateString("pt-BR", { month: "short", timeZone: "UTC" }).replace(".", "")}
                {(d.getUTCMonth() === 0 || i === 0) && (
                  <strong className="block font-semibold text-foreground">{d.getUTCFullYear()}</strong>
                )}
              </span>
            );
          })}
        </div>

        {linhas.map((l) => {
          const nome = (
            <>
              <span className="block truncate font-semibold">{l.nome}</span>
              <span className="block text-sm text-muted-foreground">{l.detalhe}</span>
            </>
          );
          const destaque = selecionada === l.id && "bg-brisa";
          return (
            <div key={l.id} className="contents">
              {aoSelecionar ? (
                <button
                  type="button"
                  aria-pressed={selecionada === l.id}
                  onClick={() => aoSelecionar(l.id)}
                  className={cn("sticky left-0 z-10 cursor-pointer border-t bg-white px-2 py-2 text-left hover:bg-muted", destaque)}
                >
                  {nome}
                </button>
              ) : (
                <div className="sticky left-0 z-10 border-t bg-white py-2 pr-2">{nome}</div>
              )}
              <div className={cn("relative border-t", destaque)}>
                <span
                  aria-hidden="true"
                  className="absolute inset-y-0 w-0.5 bg-foreground"
                  style={{ left: `${posicao(hoje)}%` }}
                />
                {l.safras.map((s) => {
                  const a = limitar(posicao(s.planting_date));
                  const b = limitar(posicao(s.harvest_date ?? s.expected_harvest_date));
                  if (b <= 0 || a >= 100) return null;
                  const fase = faseDa(s, hoje);
                  const texto = `${CULTURAS[s.crop]}. ${resumoDa(s, hoje)}`;
                  return (
                    <div
                      key={s.id}
                      title={texto}
                      className="crescer-barra absolute top-1/2 flex h-8 -translate-y-1/2 items-center"
                      style={{ left: `${a}%`, width: `${Math.max(b - a, 0.6)}%` }}
                    >
                      <span
                        aria-hidden="true"
                        className={cn(
                          "absolute inset-0 rounded transition-opacity",
                          FUNDO_CULTURA[s.crop],
                          fase === "colhida" && "opacity-35",
                          fase === "planejada" && "opacity-55",
                        )}
                      />
                      <span className="relative ml-1.5 truncate rounded bg-white px-1.5 text-sm font-semibold">
                        {texto}
                      </span>
                    </div>
                  );
                })}
                {l.safras.length === 0 && (
                  <span className="absolute inset-y-0 left-2 flex items-center text-sm text-muted-foreground">
                    Nenhuma safra registrada
                  </span>
                )}
              </div>
            </div>
          );
        })}

        <div />
        <div className="relative h-7 border-t">
          <span
            className="absolute top-1 -translate-x-1/2 text-sm font-semibold text-mata"
            style={{ left: `${posicao(hoje)}%` }}
          >
            hoje
          </span>
        </div>
      </div>
    </div>
  );
}
