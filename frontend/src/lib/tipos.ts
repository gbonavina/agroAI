// Espelham os schemas de backend/app/schemas
export type Cultura = "soja" | "milho" | "cafe" | "cana" | "laranja";

export const CULTURAS: Record<Cultura, string> = {
  soja: "Soja",
  milho: "Milho",
  cafe: "Café",
  cana: "Cana",
  laranja: "Laranja",
};
export const LISTA_CULTURAS = Object.keys(CULTURAS) as Cultura[];

export const UFS = [
  "AC", "AL", "AP", "AM", "BA", "CE", "DF", "ES", "GO", "MA", "MT", "MS", "MG", "PA",
  "PB", "PR", "PE", "PI", "RJ", "RN", "RS", "RO", "RR", "SC", "SP", "SE", "TO",
] as const;

export type Pagina<T> = { items: T[]; total: number; limit: number; offset: number };

export type Usuario = { id: number; email: string };

export type Fazenda = { id: number; name: string; municipality: string; state: string };

export type DiaPrevisto = {
  day: string;
  weather_code: number;
  rain_mm: number;
  rain_probability: number;
  temp_min: number;
  temp_max: number;
  wind_max_kmh: number;
};
export type Previsao = { location: "fields" | "municipality"; days: DiaPrevisto[] };

export type Poligono = { type: "Polygon"; coordinates: [number, number][][] };

export type Talhao = {
  id: number;
  farm_id: number;
  name: string;
  geometry: Poligono;
  area_ha: number;
};

export type Safra = {
  id: number;
  field_id: number;
  crop: Cultura;
  planting_date: string;
  expected_harvest_date: string;
  harvest_date: string | null;
};

export type Fonte = {
  chunk_id: string;
  document_title: string;
  series: string;
  year: number;
  page: number;
  section_path: string;
  text: string;
  pdf_url: string;
};

export type StatusMensagem = "generating" | "complete" | "failed" | "stopped";

export type Mensagem = {
  id: number;
  role: "user" | "assistant";
  status: StatusMensagem;
  content: string;
  sources: Fonte[];
};

export type Conversa = { id: number; title: string; updated_at: string };
export type ConversaCompleta = Conversa & { messages: Mensagem[] };
