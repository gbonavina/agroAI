"use client";

import { Select } from "@base-ui/react/select";
import { Check, ChevronDown } from "lucide-react";
import { CONTROLE } from "@/components/campo";
import { cn } from "@/lib/utils";

export type Opcao<V extends string = string> = { value: V; label: string; cor?: string };

/** A lista que abre, igual em todo o app. Vai dentro de um Select.Root. */
export function ListaOpcoes({ opcoes, side = "bottom" }: { opcoes: Opcao[]; side?: "top" | "bottom" }) {
  return (
    <Select.Portal>
      {/* acima das janelas de formulário */}
      <Select.Positioner side={side} align="start" sideOffset={8} alignItemWithTrigger={false} className="z-[1100]">
        <Select.Popup className="vidro min-w-(--anchor-width) origin-(--transform-origin) overflow-hidden rounded-[1.5rem] text-foreground outline-none transition-[opacity,scale] duration-150 data-[ending-style]:scale-95 data-[ending-style]:opacity-0 data-[starting-style]:scale-95 data-[starting-style]:opacity-0">
          <Select.List className="max-h-[min(19rem,var(--available-height))] scroll-py-1.5 overflow-y-auto p-1.5">
            {opcoes.map(({ value, label, cor }) => (
              <Select.Item
                key={value}
                value={value}
                className="flex h-11 cursor-pointer items-center gap-3 rounded-[1.125rem] px-3.5 font-semibold outline-none select-none data-[highlighted]:bg-sebe data-[highlighted]:text-creme"
              >
                {cor && (
                  <span
                    aria-hidden="true"
                    className="size-3 shrink-0 rounded-full border border-current/30"
                    style={{ background: cor }}
                  />
                )}
                <Select.ItemText className="flex-1 whitespace-nowrap">{label}</Select.ItemText>
                <Select.ItemIndicator>
                  <Check className="size-4" aria-hidden="true" />
                </Select.ItemIndicator>
              </Select.Item>
            ))}
          </Select.List>
        </Select.Popup>
      </Select.Positioner>
    </Select.Portal>
  );
}

/** Campo de escolha para formulários; o valor vai no FormData com o `name`. */
export function Selecao<V extends string>({
  rotulo,
  opcoes,
  vazio,
  name,
  required,
  defaultValue,
  aoMudar,
}: {
  rotulo: string;
  opcoes: Opcao<V>[];
  /** texto enquanto nada foi escolhido */
  vazio: string;
  name: string;
  required?: boolean;
  defaultValue?: V;
  aoMudar?: (valor: V) => void;
}) {
  return (
    <div>
      <Select.Root
        items={opcoes}
        name={name}
        required={required}
        defaultValue={defaultValue ?? null}
        onValueChange={(v) => v && aoMudar?.(v as V)}
      >
        <Select.Label className="block w-fit font-semibold">{rotulo}</Select.Label>
        <Select.Trigger className={cn(CONTROLE, "group flex cursor-pointer items-center justify-between gap-2 text-left")}>
          <Select.Value placeholder={vazio} className="truncate data-[placeholder]:text-muted-foreground" />
          <Select.Icon className="shrink-0 transition-transform duration-150 group-data-[popup-open]:rotate-180">
            <ChevronDown className="size-4" aria-hidden="true" />
          </Select.Icon>
        </Select.Trigger>
        <ListaOpcoes opcoes={opcoes} />
      </Select.Root>
    </div>
  );
}
