import { ExternalLink } from "lucide-react";
import type { Fonte } from "@/lib/tipos";
import { cn } from "@/lib/utils";
import { Prosa } from "./prosa";

/** Fontes de uma resposta, numeradas como no texto. A ativa mostra o trecho usado. */
export function Fontes({
  fontes,
  ativa,
  aoEscolher,
}: {
  fontes: Fonte[];
  ativa: number | null;
  aoEscolher: (n: number | null) => void;
}) {
  return (
    <ol className="divide-y border-y" aria-label="Fontes da resposta">
      {fontes.map((f, i) => {
        const n = i + 1;
        const aberta = ativa === n;
        return (
          <li
            key={f.chunk_id}
            className="animate-in fade-in slide-in-from-right-4 fill-mode-both duration-500"
            style={{ animationDelay: `${i * 90}ms` }}
          >
            <button
              type="button"
              aria-expanded={aberta}
              onClick={() => aoEscolher(aberta ? null : n)}
              className="flex w-full cursor-pointer gap-3 py-3 text-left"
            >
              <span
                className={cn(
                  "mt-0.5 inline-flex h-6 min-w-6 items-center justify-center rounded text-sm font-bold",
                  aberta ? "bg-mata text-folha" : "bg-brisa text-link",
                )}
              >
                {n}
              </span>
              <span className="min-w-0">
                <span className="block leading-snug font-semibold">{f.document_title}</span>
                <span className="block text-sm text-muted-foreground">
                  {f.series}, {f.year}, página {f.page}
                </span>
              </span>
            </button>
            {aberta && (
              <div className="animate-in fade-in slide-in-from-top-2 pb-4 pl-9 text-[0.95rem] leading-relaxed">
                <Prosa texto={f.text} className="max-h-80 overflow-y-auto" />
                <a
                  href={`${f.pdf_url}#page=${f.page}`}
                  target="_blank"
                  rel="noreferrer"
                  className="mt-3 inline-flex items-center gap-1.5 font-semibold text-link underline underline-offset-4"
                >
                  Abrir o PDF na página {f.page}
                  <ExternalLink className="size-4" aria-hidden="true" />
                </a>
              </div>
            )}
          </li>
        );
      })}
    </ol>
  );
}
