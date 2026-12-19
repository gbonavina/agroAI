"use client";

import { animate, useInView, type AnimationPlaybackControls } from "motion/react";
import { Pause, Play } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { CalendarioSafras, type LinhaCalendario } from "@/components/calendario-safras";
import { Button } from "@/components/ui/button";
import { useMenosMovimento } from "@/lib/movimento";
import { diasEntre, formatarData, lerData } from "@/lib/datas";
import type { Cultura } from "@/lib/tipos";

const PRIMEIRO_DIA = "2026-05-06";
const ULTIMO_DIA = "2027-08-10";
const PARADA = diasEntre(PRIMEIRO_DIA, "2027-01-25");
const TOTAL = diasEntre(PRIMEIRO_DIA, ULTIMO_DIA);
const DIAS_POR_SEGUNDO = 48;

const somar = (iso: string, dias: number) =>
  new Date(lerData(iso).getTime() + dias * 86_400_000).toISOString().slice(0, 10);

type SafraExemplo = { id: number; crop: Cultura; plantio: string; colheita: string };
const TALHOES: { id: number; nome: string; detalhe: string; safras: SafraExemplo[] }[] = [
  {
    id: 1,
    nome: "Pivô da sede",
    detalhe: "104 ha",
    safras: [
      { id: 1, crop: "milho", plantio: "2026-05-14", colheita: "2026-09-24" },
      { id: 2, crop: "soja", plantio: "2026-10-20", colheita: "2027-02-22" },
    ],
  },
  {
    id: 2,
    nome: "Baixada",
    detalhe: "38,5 ha",
    safras: [{ id: 3, crop: "cana", plantio: "2026-06-08", colheita: "2027-07-12" }],
  },
  {
    id: 3,
    nome: "Encosta do café",
    detalhe: "12,3 ha",
    safras: [{ id: 4, crop: "cafe", plantio: "2026-09-10", colheita: "2027-06-15" }],
  },
];

/** O visitante passa o tempo e vê o calendário acompanhar. */
export function SimuladorSafra() {
  const caixa = useRef<HTMLDivElement>(null);
  const visivel = useInView(caixa, { once: true, amount: 0.4 });
  const semMovimento = useMenosMovimento();
  const animacao = useRef<AnimationPlaybackControls | null>(null);
  const [dia, setDia] = useState(0);
  const [tocando, setTocando] = useState(false);

  function tocar(de: number, ate: number) {
    animacao.current?.stop();
    setTocando(true);
    animacao.current = animate(de, ate, {
      duration: (ate - de) / DIAS_POR_SEGUNDO,
      ease: "linear",
      onUpdate: (v) => setDia(Math.round(v)),
      onComplete: () => setTocando(false),
    });
  }
  function pausar() {
    animacao.current?.stop();
    setTocando(false);
  }

  useEffect(() => {
    if (!visivel) return;
    const inicio = setTimeout(() => (semMovimento ? setDia(PARADA) : tocar(0, PARADA)), 300);
    return () => {
      clearTimeout(inicio);
      animacao.current?.stop();
    };
  }, [visivel, semMovimento]);

  const hoje = somar(PRIMEIRO_DIA, dia);
  const linhas: LinhaCalendario[] = TALHOES.map((t) => ({
    ...t,
    safras: t.safras.map((s) => ({
      id: s.id,
      crop: s.crop,
      planting_date: s.plantio,
      expected_harvest_date: s.colheita,
      harvest_date: hoje >= s.colheita ? s.colheita : null,
    })),
  }));

  return (
    <div ref={caixa} className="claro overflow-hidden rounded-lg bg-card text-foreground">
      <div className="p-4 sm:p-8">
        <CalendarioSafras linhas={linhas} hoje={hoje} base="2026-12-18" />
      </div>
      <div className="flex items-center gap-4 border-t bg-muted px-4 py-3 sm:px-8">
        <Button
          size="icon"
          aria-label={tocando ? "Pausar" : "Passar o tempo"}
          onClick={() => (tocando ? pausar() : tocar(dia >= TOTAL ? 0 : dia, TOTAL))}
        >
          {tocando ? <Pause className="fill-current" /> : <Play className="fill-current" />}
        </Button>
        <input
          type="range"
          min={0}
          max={TOTAL}
          value={dia}
          onChange={(e) => {
            pausar();
            setDia(Number(e.target.value));
          }}
          aria-label="Dia do ano agrícola"
          aria-valuetext={formatarData(hoje)}
          className="h-11 min-w-0 flex-1 cursor-grab accent-mata active:cursor-grabbing"
        />
        <output className="shrink-0 text-right font-semibold whitespace-nowrap tabular-nums sm:min-w-40 sm:text-lg">{formatarData(hoje)}</output>
      </div>
    </div>
  );
}
