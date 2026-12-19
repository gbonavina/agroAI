import { diasEntre, formatarData } from "./datas";
import type { Safra } from "./tipos";

export type DatasSafra = Pick<Safra, "planting_date" | "expected_harvest_date" | "harvest_date">;
export type Fase = "planejada" | "no campo" | "atrasada" | "colhida";

export function faseDa(s: DatasSafra, hoje: string): Fase {
  if (s.harvest_date) return "colhida";
  if (s.planting_date > hoje) return "planejada";
  return s.expected_harvest_date < hoje ? "atrasada" : "no campo";
}

const dias = (n: number) => (n === 1 ? "1 dia" : `${n} dias`);

export function resumoDa(s: DatasSafra, hoje: string): string {
  switch (faseDa(s, hoje)) {
    case "colhida":
      return `Colhida em ${formatarData(s.harvest_date!)}`;
    case "planejada":
      return `Plantio em ${dias(diasEntre(hoje, s.planting_date))}`;
    case "atrasada":
      return `Colheita atrasada há ${dias(diasEntre(s.expected_harvest_date, hoje))}`;
    case "no campo": {
      const faltam = diasEntre(hoje, s.expected_harvest_date);
      return faltam === 0 ? "Colheita prevista para hoje" : `Colheita em ${dias(faltam)}`;
    }
  }
}
