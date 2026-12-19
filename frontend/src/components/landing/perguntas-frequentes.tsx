"use client";

import { Accordion } from "@base-ui/react/accordion";
import { Plus } from "lucide-react";

export function PerguntasFrequentes({ itens }: { itens: { p: string; r: string }[] }) {
  return (
    <Accordion.Root className="divide-y border-y">
      {itens.map(({ p, r }) => (
        <Accordion.Item key={p} value={p}>
          <Accordion.Header>
            <Accordion.Trigger className="group flex w-full cursor-pointer items-center justify-between gap-6 py-6 text-left font-heading text-2xl leading-snug transition-colors hover:text-link lg:text-[1.75rem]">
              {p}
              <Plus
                className="size-6 shrink-0 text-link transition-transform duration-200 group-data-[panel-open]:rotate-45"
                aria-hidden="true"
              />
            </Accordion.Trigger>
          </Accordion.Header>
          <Accordion.Panel>
            <p className="max-w-[65ch] pb-6 text-lg leading-relaxed text-muted-foreground">{r}</p>
          </Accordion.Panel>
        </Accordion.Item>
      ))}
    </Accordion.Root>
  );
}
