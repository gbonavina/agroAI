import ReactMarkdown, { type Components } from "react-markdown";
import remarkGfm from "remark-gfm";
import { cn } from "@/lib/utils";

const CITACAO = /\[(\d+(?:\s*,\s*\d+)*)\](?!\()/g;

/** Markdown da API. As citações [n] viram botões quando há `aoCitar`. */
export function Prosa({
  texto,
  totalFontes = 0,
  ativa,
  aoCitar,
  className,
}: {
  texto: string;
  totalFontes?: number;
  ativa?: number | null;
  aoCitar?: (n: number) => void;
  className?: string;
}) {
  const comLinks = aoCitar
    ? texto.replace(CITACAO, (original, lista: string) => {
        const numeros = lista.split(",").map(Number);
        // número que não existe entre as fontes fica como texto
        if (numeros.some((n) => n < 1 || n > totalFontes)) return original;
        return numeros.map((n) => `[${n}](#fonte-${n})`).join("");
      })
    : texto;

  const componentes: Components = {
    a({ href, children }) {
      const n = Number(href?.match(/^#fonte-(\d+)$/)?.[1]);
      if (aoCitar && n) {
        return (
          <button
            type="button"
            onClick={() => aoCitar(n)}
            aria-label={`Ver fonte ${n}`}
            aria-pressed={ativa === n}
            className="mx-0.5 inline-flex h-6 min-w-6 cursor-pointer items-center justify-center rounded bg-brisa px-1.5 text-sm font-bold text-link transition-colors hover:bg-mata hover:text-folha aria-pressed:bg-mata aria-pressed:text-folha"
          >
            {children}
          </button>
        );
      }
      return (
        <a href={href} target="_blank" rel="noreferrer" className="underline underline-offset-2">
          {children}
        </a>
      );
    },
  };

  return (
    <div className={cn("prosa", className)}>
      <ReactMarkdown remarkPlugins={[remarkGfm]} components={componentes}>
        {comLinks}
      </ReactMarkdown>
    </div>
  );
}
