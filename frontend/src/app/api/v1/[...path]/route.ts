import { NextResponse, type NextRequest } from "next/server";
import {
  COOKIE_ACESSO,
  COOKIE_RENOVACAO,
  apagarSessao,
  gravarSessao,
  origemConfere,
  renovar,
  type Tokens,
  urlDaApi,
} from "@/lib/server/sessao";

/** Repassa a chamada para a API com o token do cookie, renovando-o quando vence. */
async function repassar(request: NextRequest, ctx: RouteContext<"/api/v1/[...path]">) {
  const { path } = await ctx.params;
  // Login e refresh devolvem tokens no corpo: só passam por /api/auth, que os guarda.
  if (path[0] === "auth" || path.includes("..")) {
    return NextResponse.json({ detail: "Não encontrado." }, { status: 404 });
  }
  if (request.method !== "GET" && !origemConfere(request)) {
    return NextResponse.json({ detail: "Origem não permitida." }, { status: 403 });
  }

  const rota = `${path.map(encodeURIComponent).join("/")}${request.nextUrl.search}`;
  const corpo = request.method === "GET" ? undefined : await request.text();
  const tipo = request.headers.get("content-type");

  const chamar = (token: string) =>
    fetch(urlDaApi(rota), {
      method: request.method,
      headers: { Authorization: `Bearer ${token}`, ...(tipo && { "Content-Type": tipo }) },
      body: corpo || undefined,
      cache: "no-store",
      signal: request.signal,
    });

  try {
    const acesso = request.cookies.get(COOKIE_ACESSO)?.value;
    const renovacao = request.cookies.get(COOKIE_RENOVACAO)?.value;
    let novos: Tokens | null = null;
    let r = acesso ? await chamar(acesso) : null;

    if ((!r || r.status === 401) && renovacao) {
      novos = await renovar(renovacao);
      if (novos) r = await chamar(novos.access_token);
    }
    if (!r || r.status === 401) {
      const resposta = NextResponse.json({ detail: "Sua sessão terminou." }, { status: 401 });
      apagarSessao(resposta);
      return resposta;
    }

    const resposta = new NextResponse(r.body, {
      status: r.status,
      headers: {
        "Content-Type": r.headers.get("content-type") ?? "application/json",
        // no-transform impede que a compressão segure os pedaços do streaming
        "Cache-Control": "no-store, no-transform",
        "X-Accel-Buffering": "no",
      },
    });
    if (novos) gravarSessao(resposta, novos);
    return resposta;
  } catch (e) {
    if (!request.signal.aborted) console.error("Falha ao chamar a API", e);
    return NextResponse.json(
      { detail: "O servidor não respondeu. Tente de novo em instantes." },
      { status: 502 },
    );
  }
}

export { repassar as GET, repassar as POST, repassar as PATCH, repassar as DELETE };
