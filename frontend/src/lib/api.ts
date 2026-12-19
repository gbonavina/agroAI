import type { Pagina } from "./tipos";

export class ErroApi extends Error {
  constructor(
    public status: number,
    mensagem: string,
  ) {
    super(mensagem);
  }
}

async function lerErro(r: Response): Promise<ErroApi> {
  const corpo = await r.json().catch(() => null);
  if (typeof corpo?.detail === "string") return new ErroApi(r.status, corpo.detail);
  // Erros de validação do FastAPI vêm em lista; só os nossos ("Value error, …") são em português
  const nossa = Array.isArray(corpo?.detail)
    ? corpo.detail.map((d: { msg?: string }) => d.msg).find((m?: string) => m?.startsWith("Value error, "))
    : undefined;
  if (nossa) return new ErroApi(r.status, nossa.replace("Value error, ", ""));
  return new ErroApi(
    r.status,
    r.status === 422
      ? "Algum campo está com valor inválido. Confira e tente de novo."
      : "Algo deu errado no servidor. Tente de novo em instantes.",
  );
}

/** fetch na API; leva para a entrada se a sessão acabou e lança ErroApi nos demais erros. */
export async function chamar(caminho: string, init?: RequestInit): Promise<Response> {
  let r: Response;
  try {
    r = await fetch(`/api/v1${caminho}`, init);
  } catch (e) {
    if (e instanceof DOMException && e.name === "AbortError") throw e;
    throw new ErroApi(0, "Sem conexão. Verifique a internet e tente de novo.");
  }
  // eslint-disable-next-line @next/next/no-location-assign-relative-destination -- carga completa, para apagar da memória os dados da conta
  if (r.status === 401) window.location.assign("/entrar");
  if (!r.ok) throw await lerErro(r);
  return r;
}

export async function buscar<T>(caminho: string): Promise<T> {
  return (await chamar(caminho)).json();
}

export async function enviar<T>(metodo: "POST" | "PATCH" | "DELETE", caminho: string, corpo?: unknown) {
  const r = await chamar(caminho, {
    method: metodo,
    headers: corpo === undefined ? undefined : { "Content-Type": "application/json" },
    body: corpo === undefined ? undefined : JSON.stringify(corpo),
  });
  return (r.status === 204 ? undefined : await r.json()) as T;
}

/** Todas as páginas de uma lista: a API devolve no máximo 100 itens por vez. */
export async function buscarTudo<T>(caminho: string): Promise<T[]> {
  const itens: T[] = [];
  for (;;) {
    const p = await buscar<Pagina<T>>(`${caminho}?limit=100&offset=${itens.length}`);
    itens.push(...p.items);
    if (p.items.length === 0 || itens.length >= p.total) return itens;
  }
}

export function mensagemDe(erro: unknown): string {
  return erro instanceof ErroApi ? erro.message : "Algo deu errado. Tente de novo.";
}
