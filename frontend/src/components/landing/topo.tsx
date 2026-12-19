"use client";

import { useMotionValueEvent, useScroll } from "motion/react";
import Link from "next/link";
import { useState } from "react";
import { Marca } from "@/components/marca";
import { buttonVariants } from "@/components/ui/button";
import { cn } from "@/lib/utils";

const LINKS = [
  ["#exemplo", "Respostas"],
  ["#acervo", "Acervo"],
  ["#safras", "Safras"],
];

/** Transparente sobre a foto; ganha fundo quando a página rola. */
export function Topo() {
  const { scrollY } = useScroll();
  const [rolou, setRolou] = useState(false);
  useMotionValueEvent(scrollY, "change", (y) => setRolou(y > 40));

  return (
    <div
      className={cn(
        "sebe fixed inset-x-0 top-0 z-50 text-creme transition-colors duration-200",
        rolou && "bg-sebe-funda",
      )}
    >
      <nav className="mx-auto flex h-20 w-full max-w-[90rem] items-center justify-between gap-4 px-4 sm:px-8 lg:px-16" aria-label="Principal">
        <a href="#" aria-label="AgroIA, voltar ao topo">
          <Marca />
        </a>
        <div className="flex items-center gap-1 sm:gap-2">
          {LINKS.map(([href, nome]) => (
            <a
              key={href}
              href={href}
              className="hidden h-11 items-center px-3 font-semibold decoration-broto decoration-1 underline-offset-8 hover:underline md:inline-flex"
            >
              {nome}
            </a>
          ))}
          <Link
            href="/entrar"
            className={cn(buttonVariants({ variant: "outline" }), "ml-2 border-broto bg-transparent text-broto hover:bg-broto hover:text-sebe-funda")}
          >
            Entrar
          </Link>
        </div>
      </nav>
    </div>
  );
}
