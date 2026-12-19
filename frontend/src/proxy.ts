import { NextResponse, type NextRequest } from "next/server";

// Só decide a tela pela presença do cookie. Quem valida a sessão é a API, a cada chamada.
export function proxy(request: NextRequest) {
  const temSessao = request.cookies.has("agroia_renovacao");
  const areaLogada = request.nextUrl.pathname.startsWith("/app");
  if (areaLogada && !temSessao) return NextResponse.redirect(new URL("/entrar", request.url));
  if (!areaLogada && temSessao) return NextResponse.redirect(new URL("/app/perguntas", request.url));
  return NextResponse.next();
}

export const config = { matcher: ["/app/:path*", "/entrar", "/criar-conta"] };
