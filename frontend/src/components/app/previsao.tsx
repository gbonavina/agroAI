"use client";

import { Cloud, CloudFog, CloudLightning, CloudRain, CloudSun, Snowflake, Sun, type LucideIcon } from "lucide-react";
import useSWR from "swr";
import { Button } from "@/components/ui/button";
import { buscar, mensagemDe } from "@/lib/api";
import { hojeIso, lerData } from "@/lib/datas";
import type { DiaPrevisto, Previsao as Dados } from "@/lib/tipos";
import { cn } from "@/lib/utils";

/** Códigos WMO que a Open-Meteo usa, do maior para o menor. */
const TEMPO: [minimo: number, nome: string, Icone: LucideIcon][] = [
  [95, "Tempestade", CloudLightning],
  [85, "Neve", Snowflake],
  [80, "Pancadas de chuva", CloudRain],
  [71, "Neve", Snowflake],
  [51, "Chuva", CloudRain],
  [45, "Nevoeiro", CloudFog],
  [3, "Nublado", Cloud],
  [1, "Sol entre nuvens", CloudSun],
  [0, "Céu limpo", Sun],
];

const tempoDe = (codigo: number) => TEMPO.find(([minimo]) => codigo >= minimo) ?? TEMPO[TEMPO.length - 1];

const diaDaSemana = (iso: string, formato: "short" | "long") =>
  lerData(iso).toLocaleDateString("pt-BR", { weekday: formato, timeZone: "UTC" }).replace(".", "");

const mm = (n: number) => n.toLocaleString("pt-BR", { maximumFractionDigits: n < 10 ? 1 : 0 });

function Dia({ dia, hoje }: { dia: DiaPrevisto; hoje: boolean }) {
  const [, nome, Icone] = tempoDe(dia.weather_code);
  const chove = dia.rain_mm >= 0.1;
  return (
    <li className={cn("flex min-w-0 flex-col items-center rounded-lg py-2 text-center", hoje && "bg-brisa")}>
      <span className="sr-only">
        {hoje ? "Hoje" : diaDaSemana(dia.day, "long")}: {nome}, máxima de {Math.round(dia.temp_max)} graus, mínima de{" "}
        {Math.round(dia.temp_min)} graus, {mm(dia.rain_mm)} milímetros de chuva, {dia.rain_probability}% de chance.
      </span>
      <span aria-hidden="true" className="contents">
        <span className="text-sm font-semibold">{hoje ? "Hoje" : diaDaSemana(dia.day, "short")}</span>
        <Icone className={cn("my-1.5 size-7", chove ? "text-ring" : "text-milho")} strokeWidth={1.75} />
        <span className="font-semibold">{Math.round(dia.temp_max)}°</span>
        <span className="text-sm text-muted-foreground">{Math.round(dia.temp_min)}°</span>
        <span className={cn("mt-1 text-[0.6875rem] tracking-tight whitespace-nowrap sm:text-xs sm:tracking-normal", chove ? "font-semibold" : "text-muted-foreground")}>
          {mm(dia.rain_mm)} mm
        </span>
        <span className="text-xs text-muted-foreground">{dia.rain_probability}%</span>
      </span>
    </li>
  );
}

/** Previsão de 7 dias da fazenda. Se a API do tempo falhar, só este pedaço mostra o aviso. */
export function Previsao({ fazendaId }: { fazendaId: number }) {
  const { data, error, isValidating, mutate } = useSWR(`/farms/${fazendaId}/forecast`, buscar<Dados>, {
    revalidateOnFocus: false,
    shouldRetryOnError: false,
  });

  // a altura mínima é a da previsão pronta, para a página não pular
  return (
    <div className="min-h-44">
      {data ? (
        <>
          <ol className="grid grid-cols-7 gap-1" aria-label="Previsão para 7 dias">
            {data.days.map((d) => (
              <Dia key={d.day} dia={d} hoje={d.day === hojeIso()} />
            ))}
          </ol>
          {data.location === "municipality" && (
            <p className="mt-2 text-sm text-muted-foreground">
              Previsão para o centro do município. Desenhe um talhão para ver a da sua área.
            </p>
          )}
        </>
      ) : error && !isValidating ? (
        <div role="alert" className="rounded-lg bg-muted p-4">
          <p>{mensagemDe(error)}</p>
          <Button variant="outline" size="sm" className="mt-3" onClick={() => mutate()}>
            Tentar de novo
          </Button>
        </div>
      ) : (
        <div role="status" className="grid grid-cols-7 gap-1">
          <span className="sr-only">Buscando a previsão do tempo…</span>
          {Array.from({ length: 7 }, (_, i) => (
            <div key={i} className="h-40 animate-pulse rounded-lg bg-muted" />
          ))}
        </div>
      )}
    </div>
  );
}
