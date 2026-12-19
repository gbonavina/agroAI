"use client";

import { Tabs } from "@base-ui/react/tabs";
import Image, { type StaticImageData } from "next/image";
import { PlantaIcone } from "@/components/planta";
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

export function Acervo() {
  return (
    <Tabs.Root defaultValue="soja">
      <Tabs.List aria-label="Culturas" className="relative z-0 flex w-fit max-w-full flex-wrap gap-1">
        {LISTA_CULTURAS.map((c) => (
          <Tabs.Tab
            key={c}
            value={c}
            className="group flex cursor-pointer items-end gap-2 px-3 py-2 font-heading text-2xl font-bold transition-colors sm:px-5 sm:text-3xl"
          >
            <PlantaIcone
              cultura={c}
              className="h-10 origin-bottom transition-transform duration-300 group-hover:scale-110 group-data-[active]:scale-125 max-sm:hidden"
            />
            {CULTURAS[c]}
          </Tabs.Tab>
        ))}
        {/* fundo amarelo que desliza até a aba escolhida */}
        <Tabs.Indicator className="absolute top-0 left-0 -z-10 h-(--active-tab-height) w-(--active-tab-width) translate-x-(--active-tab-left) translate-y-(--active-tab-top) rounded-lg bg-ipe transition-all duration-400 ease-[cubic-bezier(.3,1.4,.5,1)]" />
      </Tabs.List>
      {LISTA_CULTURAS.map((c) => (
        <Tabs.Panel key={c} value={c} className="mt-10 grid gap-10 outline-offset-8 lg:grid-cols-2 lg:gap-16">
          <div className="group relative min-h-72 overflow-hidden rounded-lg sm:min-h-96">
            <div className="revelar-foto absolute inset-0">
              <Image
                src={FOTOS[c].src}
                alt={FOTOS[c].alt}
                fill
                sizes="(min-width: 1024px) 50vw, 100vw"
                className="object-cover transition-transform duration-1000 group-hover:scale-108"
              />
            </div>
          </div>
          <ul className="divide-y divide-mata/20">
            {ACERVO[c].map((p, i) => (
              <li
                key={p.url}
                className="animate-in fade-in slide-in-from-right-8 fill-mode-both duration-500"
                style={{ animationDelay: `${i * 70}ms` }}
              >
                <a
                  href={p.url}
                  target="_blank"
                  rel="noreferrer"
                  className="block rounded-lg py-4 transition-all duration-300 hover:bg-white hover:px-4"
                >
                  <span className="block text-lg leading-snug font-semibold">{p.titulo}</span>
                  <span className="mt-1 block text-muted-foreground">
                    {p.unidade}, {p.ano}. {p.serie}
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
