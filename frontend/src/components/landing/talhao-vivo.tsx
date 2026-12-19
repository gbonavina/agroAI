"use client";

import Image from "next/image";
import { useRef, useState } from "react";
import { formatarHa } from "@/lib/geo";
import { CULTURAS, LISTA_CULTURAS, type Cultura } from "@/lib/tipos";
import fundo from "../../../public/imagens/talhoes-lem.webp";

// Recorte de 1200 x 800 px do mosaico Sentinel-2 no zoom 14, perto de Luís Eduardo
// Magalhães (BA), latitude -12,2°. A essa latitude cada pixel mede 9,34 m no terreno.
const LARGURA = 1200;
const ALTURA = 800;
const HA_POR_PX2 = 9.34 ** 2 / 10_000;
const FILEIRAS = 9;

type XY = { x: number; y: number };
const INICIAL: XY[] = [
  { x: 754, y: 278 },
  { x: 911, y: 314 },
  { x: 883, y: 523 },
  { x: 716, y: 489 },
];

/** Cores vivas, para destacar as fileiras sobre a imagem de satélite. */
const COR_PLANTIO: Record<Cultura, string> = {
  soja: "var(--soja-viva)",
  milho: "var(--milho-viva)",
  cafe: "var(--cafe-viva)",
  cana: "var(--cana-viva)",
  laranja: "var(--laranja-viva)",
};

const area = (p: XY[]) =>
  Math.abs(p.reduce((s, a, i) => s + a.x * p[(i + 1) % 4].y - p[(i + 1) % 4].x * a.y, 0)) / 2;

/** Com quatro cantos, só continua convexo se todas as curvas forem para o mesmo lado. */
const valido = (p: XY[]) => {
  const giros = p.map((a, i) => {
    const b = p[(i + 1) % 4];
    const c = p[(i + 2) % 4];
    return Math.sign((b.x - a.x) * (c.y - b.y) - (b.y - a.y) * (c.x - b.x));
  });
  return giros.every((g) => g !== 0 && g === giros[0]);
};

const entre = (a: XY, b: XY, t: number): XY => ({ x: a.x + (b.x - a.x) * t, y: a.y + (b.y - a.y) * t });

/** Fileiras de uma borda à outra, acompanhando o formato do talhão. */
function fileirasDoPlantio([a, b, c, d]: XY[]) {
  return Array.from({ length: FILEIRAS }, (_, i) => {
    const t = (i + 0.6) / (FILEIRAS + 0.2);
    const esquerda = entre(a, d, t);
    const direita = entre(b, c, t);
    const de = entre(esquerda, direita, 0.07);
    const ate = entre(esquerda, direita, 0.93);
    return `M${de.x.toFixed(1)} ${de.y.toFixed(1)}L${ate.x.toFixed(1)} ${ate.y.toFixed(1)}`;
  }).join("");
}

export function TalhaoVivo() {
  const svg = useRef<SVGSVGElement>(null);
  const [cantos, setCantos] = useState(INICIAL);
  const [mexeu, setMexeu] = useState(false);
  const [cultura, setCultura] = useState<Cultura>("soja");

  function mover(i: number, x: number, y: number) {
    const novo = {
      x: Math.min(LARGURA - 20, Math.max(240, x)),
      y: Math.min(ALTURA - 130, Math.max(110, y)),
    };
    setCantos((atual) => {
      const proximo = atual.map((c, j) => (j === i ? novo : c));
      return valido(proximo) ? proximo : atual;
    });
    setMexeu(true);
  }

  const centro = {
    x: cantos.reduce((s, c) => s + c.x, 0) / 4,
    y: cantos.reduce((s, c) => s + c.y, 0) / 4,
  };
  const ha = formatarHa(area(cantos) * HA_POR_PX2);

  return (
    <div className="flex h-full flex-col">
      <div className="relative min-h-[24rem] flex-1 overflow-hidden sm:min-h-[30rem] lg:min-h-[36rem]">
        <Image
          src={fundo}
          alt="Imagem de satélite de talhões e pivôs de irrigação no oeste da Bahia"
          fill
          sizes="(min-width: 1024px) 60vw, 100vw"
          className="object-cover object-right"
        />
        <svg
          ref={svg}
          viewBox={`0 0 ${LARGURA} ${ALTURA}`}
          preserveAspectRatio="xMaxYMid slice"
          className="absolute inset-0 size-full"
          role="group"
          aria-label={`Talhão de exemplo com ${ha}. Mova os cantos para mudar a área.`}
        >
          <polygon
            points={cantos.map((c) => `${c.x},${c.y}`).join(" ")}
            fill="var(--terra-mapa)"
            fillOpacity={0.45}
            stroke="var(--ipe)"
            strokeWidth={4}
            strokeLinejoin="round"
          />

          <g>
            {/* a key refaz a entrada suave a cada cultura escolhida */}
            <path
              key={cultura}
              d={fileirasDoPlantio(cantos)}
              fill="none"
              stroke={COR_PLANTIO[cultura]}
              strokeWidth={8}
              strokeLinecap="round"
              strokeDasharray="0.1 13"
              className="animate-in fade-in duration-500"
            />
          </g>

          <g>
            <text
              x={centro.x}
              y={centro.y + 10}
              textAnchor="middle"
              className="pointer-events-none fill-folha font-heading text-[46px] font-bold lg:text-[34px]"
              stroke="var(--mata-funda)"
              strokeOpacity={0.75}
              strokeWidth={7}
              paintOrder="stroke"
            >
              {ha}
            </text>
            {!mexeu && (
              <text
                x={centro.x}
                y={Math.min(...cantos.map((c) => c.y)) - 28}
                textAnchor="middle"
                className="pointer-events-none fill-folha text-[32px] font-semibold lg:text-[20px]"
                stroke="var(--mata-funda)"
                strokeOpacity={0.6}
                strokeWidth={5}
                paintOrder="stroke"
              >
                Arraste os cantos
              </text>
            )}
            {cantos.map((c, i) => (
              <g key={i}>
                {/* área de toque, maior que o canto visível */}
                <circle
                  cx={c.x}
                  cy={c.y}
                  r={34}
                  fill="transparent"
                  style={{ touchAction: "none" }}
                  className="peer cursor-grab rounded-full active:cursor-grabbing"
                  tabIndex={0}
                  role="slider"
                  aria-label={`Canto ${i + 1}. Use as setas para mover.`}
                  aria-valuenow={Math.round(area(cantos) * HA_POR_PX2)}
                  aria-valuetext={ha}
                  onPointerDown={(e) => e.currentTarget.setPointerCapture(e.pointerId)}
                  onPointerMove={(e) => {
                    const matriz = svg.current?.getScreenCTM();
                    if (!matriz || !e.currentTarget.hasPointerCapture(e.pointerId)) return;
                    const p = new DOMPoint(e.clientX, e.clientY).matrixTransform(matriz.inverse());
                    mover(i, p.x, p.y);
                  }}
                  onKeyDown={(e) => {
                    const passo = { ArrowLeft: [-8, 0], ArrowRight: [8, 0], ArrowUp: [0, -8], ArrowDown: [0, 8] }[e.key];
                    if (!passo) return;
                    e.preventDefault();
                    mover(i, c.x + passo[0], c.y + passo[1]);
                  }}
                />
                <circle
                  cx={c.x}
                  cy={c.y}
                  fill="var(--ipe)"
                  strokeWidth={4}
                  className="pointer-events-none stroke-mata-funda transition-[r] [r:17px] peer-hover:[r:20px] peer-focus-visible:[stroke-width:8] peer-focus-visible:stroke-folha lg:[r:11px] lg:peer-hover:[r:15px]"
                />
              </g>
            ))}
          </g>
        </svg>
      </div>

      <div role="group" aria-label="Escolha o que plantar no talhão" className="grid grid-cols-5 bg-mata">
        {LISTA_CULTURAS.map((c) => (
          <button
            key={c}
            type="button"
            aria-pressed={cultura === c}
            onClick={() => setCultura(c)}
            className="flex h-13 cursor-pointer items-center justify-center gap-2 font-semibold transition-colors -outline-offset-4 hover:bg-folha/10 active:bg-folha/20 aria-pressed:bg-folha aria-pressed:text-mata max-sm:text-sm"
          >
            <span
              aria-hidden="true"
              className="size-3 rounded-[2px] border border-mata-funda/40 max-sm:hidden"
              style={{ background: COR_PLANTIO[c] }}
            />
            {CULTURAS[c]}
          </button>
        ))}
      </div>
    </div>
  );
}
