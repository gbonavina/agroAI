"use client";

import { useInView } from "motion/react";
import { useEffect, useRef, useState } from "react";
import { Fontes } from "@/components/fontes";
import { Brotando, PlantaIcone } from "@/components/planta";
import { Prosa } from "@/components/prosa";
import { BorderBeam } from "@/components/ui/border-beam";
import { useMenosMovimento } from "@/lib/movimento";
import { EXEMPLOS, type Exemplo } from "./exemplos";

const BUSCA_MS = 1100;
const PASSO_MS = 24;
const LETRAS_POR_PASSO = 4;

/** Corta o texto sem deixar markdown pela metade. */
function parcial(texto: string, letras: number) {
  let t = texto.slice(0, letras).replace(/\[\d*$/, "").replace(/\*$/, "");
  if ((t.match(/\*\*/g)?.length ?? 0) % 2) t = t.trimEnd().endsWith("**") ? t.trimEnd().slice(0, -2) : `${t.trimEnd()}**`;
  return t;
}

export function ExemploResposta() {
  const caixa = useRef<HTMLDivElement>(null);
  const visivel = useInView(caixa, { once: true, amount: 0.3 });
  const [escolhida, setEscolhida] = useState(0);

  return (
    <div ref={caixa}>
      <div role="group" aria-label="Escolha uma pergunta" className="flex flex-col gap-2.5 lg:flex-row">
        {EXEMPLOS.map((e, i) => (
          <button
            key={e.pergunta}
            type="button"
            aria-pressed={escolhida === i}
            onClick={() => setEscolhida(i)}
            className="group flex flex-1 cursor-pointer items-center gap-3 rounded-lg bg-brisa px-4 py-3 text-left text-lg leading-snug font-semibold text-mata transition-all hover:-translate-y-1 aria-pressed:bg-mata aria-pressed:text-white"
          >
            <PlantaIcone cultura={e.cultura} className="h-12 origin-bottom transition-transform group-hover:scale-115" />
            {e.pergunta}
          </button>
        ))}
      </div>
      <div className="relative mt-6 rounded-lg border-2 p-5 sm:p-9">
        <Digitada key={escolhida} exemplo={EXEMPLOS[escolhida]} comecar={visivel} />
      </div>
    </div>
  );
}

/** Reproduz o que acontece no sistema: busca, mostra as fontes e escreve a resposta. */
function Digitada({ exemplo, comecar }: { exemplo: Exemplo; comecar: boolean }) {
  const { resposta, fontes } = exemplo;
  const semMovimento = useMenosMovimento();
  const [achou, setAchou] = useState(false);
  const [letras, setLetras] = useState(0);
  const [ativa, setAtiva] = useState<number | null>(null);
  const pronta = semMovimento || letras >= resposta.length;
  const mostraFontes = semMovimento || achou;

  useEffect(() => {
    if (!comecar) return;
    let passo: ReturnType<typeof setInterval>;
    const espera = setTimeout(() => {
      setAchou(true);
      passo = setInterval(() => {
        setLetras((n) => {
          if (n >= resposta.length) clearInterval(passo);
          return n + LETRAS_POR_PASSO;
        });
      }, PASSO_MS);
    }, BUSCA_MS);
    return () => {
      clearTimeout(espera);
      clearInterval(passo);
    };
  }, [comecar, resposta]);

  const prosa = { totalFontes: fontes.length, ativa, aoCitar: setAtiva, className: "text-xl leading-relaxed" };

  return (
    <div className="grid gap-x-14 gap-y-10 lg:grid-cols-[minmax(0,1fr)_minmax(0,25rem)]">
      {!pronta && <BorderBeam size={160} duration={5} borderWidth={3} colorFrom="#ffc42e" colorTo="#0c5a38" />}
      <div className="relative">
        {/* reserva a altura final, para a página não pular enquanto o texto chega */}
        {!pronta && (
          <div className="invisible">
            <Prosa {...prosa} texto={resposta} />
          </div>
        )}
        <div className={pronta ? undefined : "absolute inset-0"}>
          {mostraFontes ? (
            <Prosa {...prosa} texto={pronta ? resposta : parcial(resposta, letras)} />
          ) : (
            <p className="flex items-end gap-3 text-xl text-muted-foreground">
              <Brotando /> Procurando nas publicações…
            </p>
          )}
        </div>
      </div>
      <div className="lg:min-h-96">
        {mostraFontes && (
          <>
            <h3 className="mb-3 text-xl font-semibold">De onde veio</h3>
            <Fontes fontes={fontes} ativa={ativa} aoEscolher={setAtiva} />
          </>
        )}
      </div>
    </div>
  );
}
