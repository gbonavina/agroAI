"use client";

import { useMotionValueEvent, useScroll } from "motion/react";
import Link from "next/link";
import { useState } from "react";
import { Marca } from "@/components/marca";
import { buttonVariants } from "@/components/ui/button";
import { ScrollProgress } from "@/components/ui/scroll-progress";
import { cn } from "@/lib/utils";

const LINKS = [
  ["#exemplo", "Respostas"],
  ["#acervo", "Acervo"],
  ["#safras", "Safras"],
];

/** Transparente sobre o herói; ganha fundo quando a página rola. */
export function Topo() {
  const { scrollY } = useScroll();
  const [rolou, setRolou] = useState(false);
  useMotionValueEvent(scrollY, "change", (y) => setRolou(y > 40));

  return (
    <div
      className={cn(
        "fixed inset-x-0 top-0 z-50 text-white transition-all duration-300",
        rolou ? "bg-mata py-2 shadow-lg" : "py-5",
      )}
    >
      <nav className="mx-auto flex w-full max-w-7xl items-center justify-between gap-4 px-5 sm:px-8" aria-label="Principal">
        <a href="#" aria-label="AgroIA, voltar ao topo">
          <Marca />
        </a>
        <div className="flex items-center gap-1 sm:gap-2">
          {LINKS.map(([href, nome]) => (
            <a
              key={href}
              href={href}
              className="relative hidden px-3 py-2 font-semibold after:absolute after:inset-x-3 after:bottom-1 after:h-0.5 after:origin-left after:scale-x-0 after:bg-ipe after:transition-transform after:duration-300 hover:after:scale-x-100 md:block"
            >
              {nome}
            </a>
          ))}
          <Link href="/entrar" className={cn(buttonVariants(), "bg-white text-mata hover:bg-brisa")}>
            Entrar
          </Link>
        </div>
      </nav>
      <ScrollProgress className={cn("absolute top-auto bottom-0 transition-opacity", !rolou && "opacity-0")} />
    </div>
  );
}
