"use client";

import { Select } from "@base-ui/react/select";
import { ChevronDown } from "lucide-react";
import { ListaOpcoes } from "@/components/selecao";
import { CULTURAS, LISTA_CULTURAS, type Cultura } from "@/lib/tipos";

const TODAS = "todas";
const OPCOES = [
  { value: TODAS, label: "Todas as culturas", cor: "var(--creme)" },
  ...LISTA_CULTURAS.map((c) => ({ value: c, label: CULTURAS[c], cor: `var(--${c})` })),
];

/** Limita a busca nas publicações a uma cultura; vazio busca em todas. */
export function EscolhaCultura({ valor, aoMudar }: { valor: Cultura | ""; aoMudar: (c: Cultura | "") => void }) {
  return (
    <Select.Root
      items={OPCOES}
      value={valor || TODAS}
      onValueChange={(v) => aoMudar(!v || v === TODAS ? "" : (v as Cultura))}
    >
      <Select.Trigger
        aria-label="Cultura"
        className="group inline-flex h-11 cursor-pointer items-center gap-2 rounded-full pr-3 pl-4 font-semibold transition-colors hover:bg-foreground/10 data-[popup-open]:bg-foreground/10"
      >
        <Select.Value />
        <Select.Icon className="transition-transform duration-150 group-data-[popup-open]:rotate-180">
          <ChevronDown className="size-4" aria-hidden="true" />
        </Select.Icon>
      </Select.Trigger>
      <ListaOpcoes opcoes={OPCOES} side="top" />
    </Select.Root>
  );
}
