"use client";

import { motion, useInView } from "motion/react";
import Image from "next/image";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { PlantaIcone } from "@/components/planta";
import { BorderBeam } from "@/components/ui/border-beam";
import { buttonVariants } from "@/components/ui/button";
import { useMenosMovimento } from "@/lib/movimento";
import { LISTA_CULTURAS, type Cultura } from "@/lib/tipos";
import { cn } from "@/lib/utils";
import solo from "../../../public/imagens/solo.webp";

type Pe = { id: number; x: number; y: number; cultura: Cultura };
const MAXIMO = 80;
// posições em % da área; o texto fica à esquerda
const PRIMEIROS = [[62, 70], [71, 48], [80, 82], [88, 58], [95, 88]];

/** Chamada final: cada toque na terra faz brotar uma planta. */
export function PlanteAqui() {
  const area = useRef<HTMLElement>(null);
  const visivel = useInView(area, { once: true, amount: 0.5 });
  const semMovimento = useMenosMovimento();
  const contador = useRef(0);
  const [pes, setPes] = useState<Pe[]>([]);
  const [plantados, setPlantados] = useState(0);

  function brotar(x: number, y: number) {
    const id = contador.current++;
    setPes((p) => [...p, { id, x, y, cultura: LISTA_CULTURAS[id % LISTA_CULTURAS.length] }].slice(-MAXIMO));
  }

  useEffect(() => {
    if (!visivel) return;
    const esperas = PRIMEIROS.map(([x, y], i) => setTimeout(() => brotar(x, y), 200 + i * 180));
    return () => esperas.forEach(clearTimeout);
  }, [visivel]);

  return (
    <section
      ref={area}
      className="relative isolate cursor-cell overflow-hidden bg-[#3d2113] text-white select-none"
      onClick={(e) => {
        if ((e.target as HTMLElement).closest("a, button")) return;
        const r = e.currentTarget.getBoundingClientRect();
        brotar(((e.clientX - r.left) / r.width) * 100, ((e.clientY - r.top) / r.height) * 100);
        setPlantados((n) => n + 1);
      }}
    >
      <Image src={solo} alt="" fill sizes="100vw" draggable={false} className="-z-20 object-cover opacity-70" />
      <div aria-hidden="true" className="absolute inset-0 -z-10">
        {pes.map((p) => (
          <motion.div
            key={p.id}
            className="absolute origin-bottom"
            // quem está mais embaixo aparece na frente
            style={{ left: `${p.x}%`, top: `${p.y}%`, x: "-50%", y: "-100%", zIndex: Math.round(p.y) }}
            initial={semMovimento ? false : { scaleY: 0, scaleX: 0.3 }}
            animate={{ scaleY: 1, scaleX: 1 }}
            transition={{ type: "spring", stiffness: 160, damping: 9 }}
          >
            <div className="vento origin-bottom" style={{ animationDelay: `${-(p.id % 7) * 0.4}s` }}>
              <PlantaIcone cultura={p.cultura} className="h-28 sm:h-36" />
            </div>
          </motion.div>
        ))}
      </div>
      <div className="pointer-events-none mx-auto w-full max-w-7xl px-5 py-24 sm:px-8 sm:py-36">
        <h2 className="max-w-[13ch] text-5xl font-bold tracking-tight text-shadow-[0_2px_16px_rgb(0_0_0/.5)] sm:text-7xl">
          Comece pelo primeiro talhão
        </h2>
        <p className="mt-5 max-w-[45ch] text-xl leading-relaxed text-shadow-[0_1px_8px_rgb(0_0_0/.7)]">
          Para criar a conta, bastam e-mail e senha.
        </p>
        <div className="pointer-events-auto mt-8 flex w-fit flex-wrap items-center gap-3">
          <Link href="/criar-conta" className={cn(buttonVariants({ variant: "broto", size: "lg" }), "relative")}>
            Criar conta
            <BorderBeam size={50} duration={3} borderWidth={3} colorFrom="#fff" colorTo="#0c5a38" />
          </Link>
          <button
            type="button"
            onClick={() => {
              brotar(50 + Math.random() * 46, 45 + Math.random() * 50);
              setPlantados((n) => n + 1);
            }}
            className="cursor-pointer rounded-lg bg-mata-funda/75 px-4 py-3 text-lg font-semibold transition-colors hover:bg-mata-funda"
          >
            <span aria-live="polite">
              {plantados === 0
                ? "Toque na terra para plantar"
                : `Você plantou ${plantados} ${plantados === 1 ? "pé" : "pés"}`}
            </span>
          </button>
        </div>
      </div>
    </section>
  );
}
