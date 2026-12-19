"use client";

import { useState } from "react";
import { Fontes } from "@/components/fontes";
import { Prosa } from "@/components/prosa";
import { EXEMPLOS } from "./exemplos";

/** Perguntas reais do acervo: a escolhida mostra a resposta e de onde ela veio. */
export function ExemploResposta() {
  const [escolhida, setEscolhida] = useState(0);
  const [ativa, setAtiva] = useState<number | null>(1);
  const { resposta, fontes } = EXEMPLOS[escolhida];

  return (
    <div>
      <div role="group" aria-label="Escolha uma pergunta" className="grid border-t border-foreground lg:grid-cols-3">
        {EXEMPLOS.map((e, i) => (
          <button
            key={e.pergunta}
            type="button"
            aria-pressed={escolhida === i}
            onClick={() => {
              setEscolhida(i);
              setAtiva(1);
            }}
            className="cursor-pointer border-b px-4 py-5 text-left font-heading text-[1.375rem] leading-snug transition-colors -outline-offset-4 hover:bg-secondary active:bg-secondary aria-pressed:bg-sebe aria-pressed:text-creme sm:px-6 lg:border-r lg:py-7 lg:text-2xl lg:last:border-r-0"
          >
            {e.pergunta}
          </button>
        ))}
      </div>
      <div
        className="grid gap-x-16 gap-y-10 bg-card p-5 sm:p-8 lg:min-h-[32rem] lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)] lg:p-12"
        aria-live="polite"
      >
        <Prosa
          texto={resposta}
          totalFontes={fontes.length}
          ativa={ativa}
          aoCitar={setAtiva}
          className="text-lg leading-relaxed lg:text-xl lg:leading-relaxed"
        />
        <div>
          <h3 className="mb-4 text-2xl">De onde veio</h3>
          <Fontes key={escolhida} fontes={fontes} ativa={ativa} aoEscolher={setAtiva} />
        </div>
      </div>
    </div>
  );
}
