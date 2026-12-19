import useSWRImmutable from "swr/immutable";
import type { Ponto } from "./geo";

// API pública do IBGE. É só uma ajuda (sugestões e centro do mapa): se falhar, a tela segue sem ela.
const IBGE = "https://servicodados.ibge.gov.br/api";

async function json<T>(url: string): Promise<T> {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`IBGE respondeu ${r.status}`);
  return r.json();
}

const listar = (uf: string) =>
  json<{ id: number; nome: string }[]>(`${IBGE}/v1/localidades/estados/${uf}/municipios`);

export function useMunicipios(uf: string) {
  const { data } = useSWRImmutable(uf ? ["ibge-municipios", uf] : null, ([, u]) => listar(u));
  return data?.map((m) => m.nome) ?? [];
}

const simples = (s: string) => s.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase().trim();

/** Centro do município, ou null se o nome não for reconhecido. */
export async function centroDoMunicipio(uf: string, nome: string): Promise<Ponto | null> {
  const municipio = (await listar(uf)).find((m) => simples(m.nome) === simples(nome));
  if (!municipio) return null;
  const [dados] = await json<{ centroide: { longitude: number; latitude: number } }[]>(
    `${IBGE}/v3/malhas/municipios/${municipio.id}/metadados`,
  );
  return [dados.centroide.longitude, dados.centroide.latitude];
}
