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
    <Tabs.Root defaultValue="soja">
      <Tabs.List aria-label="Culturas" className="flex overflow-x-auto border-b">
        {LISTA_CULTURAS.map((c) => (
          <Tabs.Tab
            key={c}
            value={c}
            className="-mb-px h-13 shrink-0 cursor-pointer border-b-3 border-transparent px-4 text-lg font-semibold text-muted-foreground transition-colors -outline-offset-4 hover:text-foreground data-[active]:border-mata data-[active]:text-mata sm:px-6 sm:text-xl"
          >
            {CULTURAS[c]}
          </Tabs.Tab>
        ))}
      </Tabs.List>
      {LISTA_CULTURAS.map((c) => (
        <Tabs.Panel key={c} value={c} className="mt-8 grid gap-8 outline-offset-8 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)] lg:gap-16">
          <div className="flex flex-col">
            <div className="relative min-h-64 flex-1 overflow-hidden rounded-lg bg-brisa sm:min-h-80">
              <Image src={FOTOS[c].src} alt={FOTOS[c].alt} fill sizes="(min-width: 1024px) 40vw, 100vw" className="object-cover" />
            </div>
            <div className="mt-5">
              <p className="font-semibold">Perguntas que este acervo responde</p>
              <ul className="mt-2 space-y-1 text-muted-foreground">
                {PERGUNTAS[c].map((p) => <li key={p}>{p}</li>)}
              </ul>
            </div>
          </div>
          <ul className="divide-y border-y">
            {ACERVO[c].map((p) => (
              <li key={p.url}>
                <a
                  href={p.url}
                  target="_blank"
                  rel="noreferrer"
                  className="group grid gap-x-6 gap-y-1 py-5 sm:grid-cols-[4.5rem_minmax(0,1fr)]"
                >
                  <span className="font-heading text-xl font-semibold text-mata tabular-nums">{p.ano}</span>
                  <span>
                    <span className="block text-lg leading-snug font-semibold underline-offset-4 group-hover:underline">{p.titulo}</span>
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
