import type { Poligono } from "./tipos";

/** [longitude, latitude], na ordem do GeoJSON */
export type Ponto = [number, number];

const RAIO = 6378137;
const rad = (g: number) => (g * Math.PI) / 180;

/** Área aproximada em hectares, para mostrar durante o desenho. A oficial é a da API. */
export function areaHa(pontos: Ponto[]): number {
  let soma = 0;
  pontos.forEach(([lon1, lat1], i) => {
    const [lon2, lat2] = pontos[(i + 1) % pontos.length];
    soma += rad(lon2 - lon1) * (2 + Math.sin(rad(lat1)) + Math.sin(rad(lat2)));
  });
  return Math.abs((soma * RAIO * RAIO) / 2) / 10_000;
}

const lado = (a: Ponto, b: Ponto, c: Ponto) =>
  Math.sign((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]));

/** Verdadeiro se duas bordas se cruzam: a API recusa esse polígono. */
export function cruzaASiMesmo(p: Ponto[]): boolean {
  const n = p.length;
  for (let i = 0; i < n; i++) {
    for (let j = i + 2; j < n; j++) {
      if (i === 0 && j === n - 1) continue; // bordas vizinhas
      const [a, b, c, d] = [p[i], p[i + 1], p[j], p[(j + 1) % n]];
      if (lado(a, b, c) !== lado(a, b, d) && lado(c, d, a) !== lado(c, d, b)) return true;
    }
  }
  return false;
}

/** `internos` são os furos do polígono original, que a tela não edita mas deve preservar. */
export const paraPoligono = (p: Ponto[], internos: Ponto[][] = []): Poligono => ({
  type: "Polygon",
  coordinates: [[...p, p[0]], ...internos],
});

/** Cantos do contorno externo, sem o ponto repetido do fim. */
export const cantosDe = (g: Poligono): Ponto[] => g.coordinates[0].slice(0, -1);

export const formatarHa = (ha: number) =>
  `${ha.toLocaleString("pt-BR", { maximumFractionDigits: ha < 100 ? 1 : 0 })} ha`;
