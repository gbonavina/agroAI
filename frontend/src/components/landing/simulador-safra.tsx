"use client";

import { animate, useInView, type AnimationPlaybackControls } from "motion/react";
import { Pause, Play } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { CalendarioSafras, type LinhaCalendario } from "@/components/calendario-safras";
import { Planta } from "@/components/planta";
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

/** O visitante passa o tempo e vê as plantas e o calendário acompanharem. */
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
    <div ref={caixa}>
      <Paisagem hoje={hoje} dia={dia} />
      <div className="flex items-center gap-4 rounded-b-lg bg-mata px-4 py-3 text-white sm:px-6">
        <Button
          variant="ipe"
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
          className="h-11 min-w-0 flex-1 cursor-grab accent-ipe active:cursor-grabbing"
        />
        <output className="shrink-0 text-right font-semibold whitespace-nowrap tabular-nums sm:min-w-40 sm:text-lg">{formatarData(hoje)}</output>
      </div>
      <div className="mt-8">
        <CalendarioSafras linhas={linhas} hoje={hoje} base="2026-12-18" />
      </div>
    </div>
  );
}

const PES = 5;

function Paisagem({ hoje, dia }: { hoje: string; dia: number }) {
  // o sol dá voltas enquanto os dias passam
  const sol = ((dia % 46) / 46) * 1400 - 100;
  return (
    <svg
      viewBox="0 -170 1200 500"
      preserveAspectRatio="xMidYMax slice"
      className="block aspect-[12/5] w-full rounded-t-lg sm:aspect-auto sm:h-80"
      role="img"
      aria-label={`As plantas dos três talhões em ${formatarData(hoje)}`}
    >
      <rect y="-170" width="1200" height="500" fill="#c9ebf7" />
      <circle cx={sol} cy={130 - Math.sin(((sol + 100) / 1400) * Math.PI) * 80} r="34" fill="#ffd35c" />
      <path d="M0 215Q200 150 420 205T860 190T1200 205V330H0Z" fill="#9fd3a4" />
      <path d="M0 240Q260 195 560 235T1200 225V330H0Z" fill="#6fb67c" />
      {TALHOES.map((t, i) => {
        const x = 400 * i;
        const safra = t.safras.find((s) => hoje >= s.plantio && hoje < s.colheita);
        const colhida = !safra && t.safras.some((s) => hoje >= s.colheita);
        const avanco = safra ? diasEntre(safra.plantio, hoje) / diasEntre(safra.plantio, safra.colheita) : 0;
        // cresce rápido no começo e estabiliza antes da colheita
        const tamanho = safra ? 0.1 + 0.9 * Math.min(1, avanco / 0.7) ** 0.8 : 0;
        return (
          <g key={t.id}>
            <rect x={x} y="262" width="400" height="68" fill={["#7b4a2b", "#8a5632", "#6f4327"][i]} />
            {[280, 298, 316].map((y) => (
              <path key={y} d={`M${x} ${y}h400`} stroke="#000" strokeOpacity="0.12" strokeWidth="3" />
            ))}
            {Array.from({ length: PES }, (_, n) => {
              const px = x + 50 + n * 75;
              if (safra) {
                return (
                  <g key={n} transform={`translate(${px} 270) scale(${tamanho * (safra.crop === "cana" ? 1.75 : safra.crop === "milho" ? 1.6 : 1.25)})`}>
                    <g className="vento" style={{ animationDelay: `${-(n * 0.37 + i)}s` }}>
                      <g transform="translate(-30 -100)">
                        <Planta cultura={safra.crop} />
                      </g>
                    </g>
                  </g>
                );
              }
              return colhida ? (
                <path key={n} d={`M${px - 8} 270v-14M${px} 270v-19M${px + 8} 270v-12`} stroke="#e0c070" strokeWidth="4" strokeLinecap="round" />
              ) : null;
            })}
            <text x={x + 200} y="312" textAnchor="middle" className="fill-white font-heading text-[42px] font-semibold sm:text-[24px]">
              {t.nome}
            </text>
          </g>
        );
      })}
    </svg>
  );
}
