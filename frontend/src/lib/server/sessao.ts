import "server-only";
import type { NextRequest, NextResponse } from "next/server";

/**
 * Endereço de uma rota da API, sem a barra inicial: `urlDaApi("farms")`.
 * Na Vercel, API_URL vem do binding do serviço `backend` (vercel.json) e só existe em tempo de
 * execução. Por isso é lida a cada chamada, e nunca no build nem no proxy.ts.
 */
export function urlDaApi(rota: string) {
  const base = process.env.API_URL ?? (process.env.VERCEL ? undefined : "http://127.0.0.1:8000");
  if (!base) throw new Error("API_URL ausente: confira o binding do serviço backend no vercel.json");
  return new URL(`api/v1/${rota}`, base.endsWith("/") ? base : `${base}/`);
}

// Os tokens ficam em cookies httpOnly: o JavaScript da página nunca os lê.
export const COOKIE_ACESSO = "agroia_acesso";
export const COOKIE_RENOVACAO = "agroia_renovacao";
const SETE_DIAS = 60 * 60 * 24 * 7;

export type Tokens = { access_token: string; refresh_token: string };

export function gravarSessao(resposta: NextResponse, tokens: Tokens) {
  const opcoes = {
    httpOnly: true,
    sameSite: "lax",
    secure: process.env.NODE_ENV === "production",
    path: "/",
    maxAge: SETE_DIAS,
  } as const;
  resposta.cookies.set(COOKIE_ACESSO, tokens.access_token, opcoes);
  resposta.cookies.set(COOKIE_RENOVACAO, tokens.refresh_token, opcoes);
}

export function apagarSessao(resposta: NextResponse) {
  resposta.cookies.delete(COOKIE_ACESSO);
  resposta.cookies.delete(COOKIE_RENOVACAO);
}

/** Recusa escrita vinda de outro site. */
export function origemConfere(request: NextRequest) {
  const origem = request.headers.get("origin");
  return !origem || new URL(origem).host === request.headers.get("host");
}

// A API revoga o refresh token no primeiro uso. Se várias requisições vencerem juntas,
// todas precisam aproveitar a mesma renovação, inclusive as que chegam logo depois com
// o cookie antigo. Vale por processo: com mais de uma instância, use um cache comum.
const renovacoes = new Map<string, Promise<Tokens | null>>();
const GUARDAR_MS = 30_000;

/** Tokens novos, ou null se a sessão acabou. Lança erro se a API estiver fora do ar. */
export function renovar(refreshToken: string): Promise<Tokens | null> {
  const emCurso = renovacoes.get(refreshToken);
  if (emCurso) return emCurso;

  const renovacao = (async () => {
    const r = await fetch(urlDaApi("auth/refresh"), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: refreshToken }),
      cache: "no-store",
    });
    if (r.status === 401) return null;
    if (!r.ok) throw new Error(`Falha ao renovar a sessão: ${r.status}`);
    return (await r.json()) as Tokens;
  })();

  renovacoes.set(refreshToken, renovacao);
  renovacao.then(
    () => setTimeout(() => renovacoes.delete(refreshToken), GUARDAR_MS),
    () => renovacoes.delete(refreshToken),
  );
  return renovacao;
}
