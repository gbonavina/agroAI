"use client";

import { Tabs } from "@base-ui/react/tabs";
import Image, { type StaticImageData } from "next/image";
import { ACERVO } from "@/lib/acervo";
import { CULTURAS, LISTA_CULTURAS, type Cultura } from "@/lib/tipos";
import cafe from "../../../public/imagens/cafe.webp";
import cana from "../../../public/imagens/cana.webp";
import laranja from "../../../public/imagens/laranja.webp";
import milho from "../../../public/imagens/milho.webp";
import soja from "../../../public/imagens/soja.webp";

const FOTOS: Record<Cultura, { src: StaticImageData; alt: string }> = {
  soja: { src: soja, alt: "Lavoura de soja até o horizonte em Brasnorte, Mato Grosso" },
  milho: { src: milho, alt: "Milharal verde visto de perto" },
  cafe: { src: cafe, alt: "Ramo de café com frutos maduros e verdes" },
  cana: { src: cana, alt: "Canavial novo com mata ao fundo" },
  laranja: { src: laranja, alt: "Laranjas maduras no pé" },
};

const PERGUNTAS: Record<Cultura, string[]> = {
  soja: ["Como secar a soja sem perder qualidade?", "Quais nematoides atacam a soja?"],
  milho: ["Como reduzir o enfezamento do milho?"],
  cafe: ["Como irrigar o conilon no Cerrado?"],
  cana: ["Quanto fósforo a cana precisa no Cerrado?", "Como controlar a broca-da-cana com vespinha?"],
  laranja: ["Que porta-enxerto usar na laranja Pera?", "O que fazer contra a mosca-negra-dos-citros?"],
};

export function Acervo() {
  return (
    <Tabs.Root
      defaultValue="soja"
      orientation="vertical"
      className="grid gap-x-16 gap-y-10 lg:grid-cols-[minmax(0,4fr)_minmax(0,8fr)]"
    >
      <Tabs.List aria-label="Culturas" className="flex border-broto max-lg:overflow-x-auto max-lg:border-b lg:flex-col lg:border-t">
        {LISTA_CULTURAS.map((c) => (
          <Tabs.Tab
            key={c}
            value={c}
            className="shrink-0 cursor-pointer px-4 py-3 text-left font-heading text-2xl leading-tight text-muted-foreground transition-colors -outline-offset-4 hover:text-foreground data-[active]:text-broto sm:text-3xl lg:flex-1 lg:border-b lg:px-0 lg:text-[3.5rem]"
          >
            {CULTURAS[c]}
          </Tabs.Tab>
        ))}
      </Tabs.List>
      {LISTA_CULTURAS.map((c) => (
        <Tabs.Panel key={c} value={c} className="outline-offset-8">
          <div className="relative h-64 overflow-hidden bg-card sm:h-96 lg:h-[30rem]">
            <Image src={FOTOS[c].src} alt={FOTOS[c].alt} fill sizes="(min-width: 1024px) 60vw, 100vw" className="object-cover" />
          </div>
          <p className="mt-5 max-w-[70ch] text-muted-foreground">
            Perguntas que este acervo responde: {PERGUNTAS[c].join(" ")}
          </p>
          <ul className="mt-8 border-t">
            {ACERVO[c].map((p) => (
              <li key={p.url} className="border-b">
                <a
                  href={p.url}
                  target="_blank"
                  rel="noreferrer"
                  className="group grid gap-x-8 gap-y-1 py-5 sm:grid-cols-[5rem_minmax(0,1fr)]"
                >
                  <span className="font-heading text-2xl text-link tabular-nums">{p.ano}</span>
                  <span>
                    <span className="block text-lg leading-snug font-semibold decoration-broto decoration-1 underline-offset-4 group-hover:underline">
                      {p.titulo}
                    </span>
                    <span className="mt-1 block text-muted-foreground">{p.unidade}, {p.serie}</span>
                  </span>
                </a>
              </li>
            ))}
          </ul>
        </Tabs.Panel>
      ))}
    </Tabs.Root>
  );
}
