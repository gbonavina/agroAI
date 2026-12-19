import type { ComponentProps, ReactNode } from "react";
import { cn } from "@/lib/utils";

const CONTROLE =
  "mt-1.5 h-11 w-full rounded-lg border border-input bg-white px-3 text-base font-normal focus-visible:outline-offset-0";

function Rotulo({ rotulo, dica, children }: { rotulo: string; dica?: string; children: ReactNode }) {
  return (
    <label className="block font-semibold">
      {rotulo}
      {children}
      {dica && <span className="mt-1 block text-sm font-normal text-muted-foreground">{dica}</span>}
    </label>
  );
}

type Extra = { rotulo: string; dica?: string };

export function Campo({ rotulo, dica, className, ...props }: ComponentProps<"input"> & Extra) {
  return (
    <Rotulo rotulo={rotulo} dica={dica}>
      <input className={cn(CONTROLE, className)} {...props} />
    </Rotulo>
  );
}

export function Selecao({ rotulo, dica, className, children, ...props }: ComponentProps<"select"> & Extra) {
  return (
    <Rotulo rotulo={rotulo} dica={dica}>
      <select className={cn(CONTROLE, className)} {...props}>
        {children}
      </select>
    </Rotulo>
  );
}

export function Aviso({ children }: { children: ReactNode }) {
  if (!children) return null;
  return (
    <p role="alert" className="rounded-lg bg-destructive/10 px-3 py-2 font-semibold text-destructive">
      {children}
    </p>
  );
}
