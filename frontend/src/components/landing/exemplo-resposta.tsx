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
    <div className="grid overflow-hidden rounded-lg border bg-card lg:grid-cols-[minmax(0,4fr)_minmax(0,8fr)]">
      <div role="group" aria-label="Escolha uma pergunta" className="flex flex-col divide-y bg-muted max-lg:border-b lg:border-r">
        {EXEMPLOS.map((e, i) => (
          <button
            key={e.pergunta}
            type="button"
            aria-pressed={escolhida === i}
            onClick={() => {
              setEscolhida(i);
              setAtiva(1);
            }}
            className="flex-1 cursor-pointer px-5 py-4 text-left text-lg leading-snug font-semibold transition-colors -outline-offset-4 hover:bg-brisa active:bg-brisa aria-pressed:bg-mata aria-pressed:text-folha sm:px-7 lg:text-xl"
          >
            {e.pergunta}
          </button>
        ))}
      </div>
      <div className="grid gap-x-12 gap-y-8 p-5 sm:p-8 lg:min-h-[34rem] lg:p-10 xl:grid-cols-[minmax(0,1fr)_minmax(0,21rem)]" aria-live="polite">
        <Prosa
          texto={resposta}
          totalFontes={fontes.length}
          ativa={ativa}
          aoCitar={setAtiva}
          className="text-lg leading-relaxed"
        />
        <div>
          <h3 className="mb-3 text-xl font-semibold">De onde veio</h3>
          <Fontes key={escolhida} fontes={fontes} ativa={ativa} aoEscolher={setAtiva} />
        </div>
      </div>
    </div>
  );
}
