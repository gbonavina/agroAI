"use client";

import { ArrowUp } from "lucide-react";
import { useMotionValueEvent, useScroll } from "motion/react";
import { useState } from "react";
import { cn } from "@/lib/utils";

/** Aparece depois que o herói sai da tela. */
export function VoltarAoTopo() {
  const { scrollY } = useScroll();
  const [visivel, setVisivel] = useState(false);
  useMotionValueEvent(scrollY, "change", (y) => setVisivel(y > window.innerHeight * 0.8));

  return (
    <button
      type="button"
      aria-label="Voltar ao começo"
      title="Voltar ao começo"
      // a rolagem suave vem do CSS do html, que respeita quem pede menos movimento
      onClick={() => window.scrollTo({ top: 0 })}
      className={cn(
        "fixed right-4 bottom-4 z-40 flex size-12 cursor-pointer items-center justify-center rounded-full border border-folha/40 bg-mata text-folha transition-[opacity,translate,background-color] duration-200 hover:bg-mata-funda sm:right-8 sm:bottom-8",
        !visivel && "invisible translate-y-6 opacity-0",
      )}
    >
      <ArrowUp className="size-5" aria-hidden="true" />
    </button>
  );
}
