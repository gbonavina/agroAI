"use client";

import { Accordion } from "@base-ui/react/accordion";
import { Plus } from "lucide-react";

export function PerguntasFrequentes({ itens }: { itens: { p: string; r: string }[] }) {
  return (
    <Accordion.Root className="divide-y border-y">
      {itens.map(({ p, r }) => (
        <Accordion.Item key={p} value={p}>
          <Accordion.Header>
            <Accordion.Trigger className="group flex w-full cursor-pointer items-center justify-between gap-6 py-5 text-left font-sans text-xl font-semibold transition-colors hover:text-mata">
              {p}
              <span className="rounded-full bg-brisa p-2 transition-all duration-300 group-data-[panel-open]:rotate-[135deg] group-data-[panel-open]:bg-ipe">
                <Plus className="size-5" aria-hidden="true" />
              </span>
            </Accordion.Trigger>
          </Accordion.Header>
          <Accordion.Panel className="h-(--accordion-panel-height) overflow-hidden transition-[height] duration-300 ease-out data-[ending-style]:h-0 data-[starting-style]:h-0">
            <p className="max-w-[65ch] pb-6 text-lg leading-relaxed text-muted-foreground">{r}</p>
          </Accordion.Panel>
        </Accordion.Item>
      ))}
    </Accordion.Root>
  );
}
