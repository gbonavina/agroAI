import { NextResponse, type NextRequest } from "next/server";
import {
  COOKIE_RENOVACAO,
  apagarSessao,
  gravarSessao,
  origemConfere,
  type Tokens,
  urlDaApi,
} from "@/lib/server/sessao";

type Credenciais = { email: string; password: string };

function erro(detail: unknown, status: number) {
  return NextResponse.json({ detail }, { status });
}

async function entrar({ email, password }: Credenciais) {
  const r = await fetch(urlDaApi("auth/login"), {
    method: "POST",
    body: new URLSearchParams({ username: email, password }),
    cache: "no-store",
  });
  if (r.status === 401) return erro("E-mail ou senha incorretos.", 401);
  if (r.status === 403) return erro("Esta conta está desativada.", 403);
  if (!r.ok) return erro("Não foi possível entrar. Tente de novo em instantes.", 502);

  const resposta = new NextResponse(null, { status: 204 });
  gravarSessao(resposta, (await r.json()) as Tokens);
  return resposta;
}

async function criarConta(credenciais: Credenciais) {
  const r = await fetch(urlDaApi("auth/register"), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(credenciais),
    cache: "no-store",
  });
  if (r.status === 409) return erro("Este e-mail já tem conta. Entre com ele.", 409);
  if (r.status === 422) return erro("Confira o e-mail e use uma senha de 8 a 128 caracteres.", 422);
  if (!r.ok) return erro("Não foi possível criar a conta. Tente de novo em instantes.", 502);
  return entrar(credenciais);
}

async function sair(request: NextRequest) {
  const refresh_token = request.cookies.get(COOKIE_RENOVACAO)?.value;
  if (refresh_token) {
    // Mesmo se a API não responder, a sessão deste navegador acaba.
    await fetch(urlDaApi("auth/logout"), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token }),
      cache: "no-store",
    }).catch(() => undefined);
  }
  const resposta = new NextResponse(null, { status: 204 });
  apagarSessao(resposta);
  return resposta;
}

export async function POST(request: NextRequest, ctx: RouteContext<"/api/auth/[acao]">) {
  if (!origemConfere(request)) return erro("Origem não permitida.", 403);
  const { acao } = await ctx.params;
  if (acao === "sair") return sair(request);
  if (acao !== "entrar" && acao !== "criar-conta") return erro("Não encontrado.", 404);

  const corpo = await request.json().catch(() => null);
  if (typeof corpo?.email !== "string" || typeof corpo?.password !== "string") {
    return erro("Informe e-mail e senha.", 422);
  }
  if (acao === "criar-conta" && corpo.password !== corpo.password_confirmation) {
    return erro("As senhas não são iguais.", 422);
  }
  const credenciais = { email: corpo.email, password: corpo.password };
  try {
    return await (acao === "entrar" ? entrar(credenciais) : criarConta(credenciais));
  } catch (e) {
    console.error("Falha ao chamar a API", e);
    return erro("O servidor não respondeu. Tente de novo em instantes.", 502);
  }
}
