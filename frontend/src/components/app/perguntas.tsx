"use client";

import { ArrowUp, CloudRain, History, Plus, Sprout, Square } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import useSWR, { useSWRConfig } from "swr";
import useSWRInfinite from "swr/infinite";
import { Aviso } from "@/components/campo";
import { Fontes } from "@/components/fontes";
import { Prosa } from "@/components/prosa";
import { Consultando } from "@/components/consultando";
import { Button, buttonVariants } from "@/components/ui/button";
import { buscar, chamar, enviar, mensagemDe } from "@/lib/api";
import { lerEventos } from "@/lib/sse";
import {
  CULTURAS,
  LISTA_CULTURAS,
  type Conversa,
  type ConversaCompleta,
  type Cultura,
  type Fonte,
  type Pagina,
  type StatusMensagem,
} from "@/lib/tipos";
import { cn } from "@/lib/utils";
import { AcoesConversa } from "./acoes-conversa";

const POR_PAGINA = 30;

const SUGESTOES: { texto: string; cultura: Cultura | "" }[] = [
  { texto: "Vai chover nos meus talhões esta semana?", cultura: "" },
  { texto: "Como controlar a broca-do-café?", cultura: "cafe" },
  { texto: "Como manejar a cigarrinha-do-milho?", cultura: "milho" },
  { texto: "Quais nematoides mais atacam a soja?", cultura: "soja" },
  { texto: "Como prevenir o greening no pomar?", cultura: "laranja" },
];

const COR_CULTURA: Record<Cultura, string> = {
  soja: "text-soja",
  milho: "text-milho",
  cafe: "text-cafe",
  cana: "text-cana",
  laranja: "text-laranja",
};

/** Resposta que está chegando nesta aba. */
type AoVivo = {
  envio: number;
  conversaId: number | null;
  /** mensagens que a conversa já tinha: as seguintes são esta mesma troca, vinda do servidor */
  anteriores: number;
  pergunta: string;
  texto: string;
  fontes: Fonte[];
  status: StatusMensagem;
  erro?: string;
};

export function Perguntas() {
  const router = useRouter();
  const { mutate } = useSWRConfig();
  const id = Number(useSearchParams().get("c")) || null;
  const [historicoAberto, setHistoricoAberto] = useState(false);

  const historico = useSWRInfinite(
    (i, anterior: Pagina<Conversa> | null) =>
      anterior && anterior.offset + anterior.items.length >= anterior.total
        ? null
        : `/conversations?limit=${POR_PAGINA}&offset=${i * POR_PAGINA}`,
    buscar<Pagina<Conversa>>,
  );
  const conversas = historico.data?.flatMap((p) => p.items) ?? [];
  const total = historico.data?.[0]?.total ?? 0;

  const [aoVivo, setAoVivo] = useState<AoVivo | null>(null);
  const visivel = aoVivo?.conversaId === id ? aoVivo : null;

  const conversa = useSWR(id === null ? null : `/conversations/${id}`, buscar<ConversaCompleta>, {
    // gerando sem ninguém ouvindo aqui (aba reaberta): consulta até ficar pronta
    refreshInterval: (c) => (!visivel && c?.messages.at(-1)?.status === "generating" ? 2000 : 0),
  });
  const [cultura, setCultura] = useState<Cultura | "">("");
  const [rascunho, setRascunho] = useState("");
  const [erro, setErro] = useState("");

  const idAtual = useRef(id);
  useEffect(() => {
    idAtual.current = id;
  }, [id]);
  const envios = useRef(0);
  const leitura = useRef<AbortController | null>(null);
  const fim = useRef<HTMLDivElement>(null);

  const gravadas = id ? (conversa.data?.messages ?? []) : [];
  const mensagens = visivel ? gravadas.slice(0, visivel.anteriores) : gravadas;
  const gerando = (visivel ?? mensagens.at(-1))?.status === "generating";
  const quantidade = mensagens.length + (visivel ? 2 : 0);

  useEffect(() => {
    if (quantidade) fim.current?.scrollIntoView({ block: "end" });
  }, [id, quantidade]);

  async function perguntar(pergunta: string, crop: Cultura | "") {
    pergunta = pergunta.trim();
    if (pergunta.length < 3 || gerando) return;

    // Deixa de ouvir uma resposta de outra conversa; ela continua sendo gerada no servidor.
    leitura.current?.abort();
    const controle = new AbortController();
    leitura.current = controle;
    const envio = ++envios.current;
    const mudar = (f: (a: AoVivo) => AoVivo) => setAoVivo((a) => (a?.envio === envio ? f(a) : a));

    let conversaId = id;
    let comecou = false;
    let terminou = false;
    setErro("");
    setRascunho("");
    setAoVivo({
      envio,
      conversaId,
      anteriores: gravadas.length,
      pergunta,
      texto: "",
      fontes: [],
      status: "generating",
    });

    try {
      const r = await chamar("/rag/ask/stream", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: pergunta, crop: crop || null, conversation_id: id }),
        signal: controle.signal,
      });
      for await (const { evento, dados } of lerEventos(r.body!)) {
        if (evento === "conversation") {
          comecou = true;
          conversaId = dados.conversation_id;
          const novoId = conversaId;
          mudar((a) => ({ ...a, conversaId: novoId }));
          if (id === null && idAtual.current === null) router.replace(`/app/perguntas?c=${novoId}`, { scroll: false });
          historico.mutate();
        } else if (evento === "sources") {
          mudar((a) => ({ ...a, fontes: dados }));
        } else if (evento === "token") {
          mudar((a) => ({ ...a, texto: a.texto + dados.text }));
        } else {
          terminou = true;
          // a próxima pergunta conta as mensagens gravadas, então a lista precisa estar em dia
          await mutate(`/conversations/${conversaId}`).catch(() => undefined);
          const status = evento === "done" ? "complete" : evento === "stopped" ? "stopped" : "failed";
          mudar((a) => ({ ...a, status }));
        }
      }
      if (!terminou) throw new Error("conexão encerrada antes do fim");
    } catch (e) {
      if (controle.signal.aborted) return;
      setAoVivo((a) => (a?.envio === envio ? null : a));
      if (comecou) {
        // caiu no meio: a resposta continua no servidor e a consulta periódica a traz
        await mutate(`/conversations/${conversaId}`).catch(() => undefined);
      } else {
        setRascunho(pergunta);
        setErro(mensagemDe(e));
      }
    }
  }

  async function parar() {
    if (!id) return;
    try {
      await enviar("POST", `/conversations/${id}/stop`);
      if (!visivel) await conversa.mutate();
    } catch (e) {
      setErro(mensagemDe(e));
    }
  }

  function aoExcluir(excluida: number) {
    if (aoVivo?.conversaId === excluida) {
      leitura.current?.abort();
      setAoVivo(null);
    }
    if (id === excluida) router.replace("/app/perguntas");
    mutate(`/conversations/${excluida}`, undefined, { revalidate: false });
    historico.mutate();
  }

  const vazia = id === null && !visivel;

  return (
    <div className="flex h-full">
      <aside
        className={cn(
          "w-full shrink-0 flex-col border-r bg-muted lg:flex lg:w-72",
          historicoAberto ? "flex" : "hidden",
        )}
        aria-label="Histórico de perguntas"
      >
        <div className="p-3">
          <Link
            href="/app/perguntas"
            onClick={() => setHistoricoAberto(false)}
            className={cn(buttonVariants({ variant: "default" }), "w-full")}
          >
            <Plus aria-hidden="true" /> Nova pergunta
          </Link>
        </div>
        <nav className="min-h-0 flex-1 overflow-y-auto px-3 pb-3">
          <ul className="space-y-0.5">
            {conversas.map((c) => (
              <li
                key={c.id}
                className={cn("flex items-center gap-1 rounded-lg pr-1 hover:bg-brisa", c.id === id && "bg-brisa")}
              >
                <Link
                  href={`/app/perguntas?c=${c.id}`}
                  onClick={() => setHistoricoAberto(false)}
                  aria-current={c.id === id ? "page" : undefined}
                  className="my-2 ml-3 line-clamp-2 min-w-0 flex-1 leading-snug wrap-break-word aria-[current]:font-semibold"
                >
                  {c.title}
                </Link>
                <AcoesConversa
                  conversa={c}
                  aoRenomear={() => historico.mutate()}
                  aoExcluir={() => aoExcluir(c.id)}
                />
              </li>
            ))}
          </ul>
          {historico.error && <Aviso>{mensagemDe(historico.error)}</Aviso>}
          {historico.data && total === 0 && (
            <p className="px-3 text-muted-foreground">Suas perguntas ficam guardadas aqui.</p>
          )}
          {conversas.length < total && (
            <Button
              variant="ghost"
              className="mt-2 w-full"
              disabled={historico.isValidating}
              onClick={() => historico.setSize((n) => n + 1)}
            >
              Mostrar mais antigas
            </Button>
          )}
        </nav>
      </aside>

      <main className={cn("min-w-0 flex-1 flex-col lg:flex", historicoAberto ? "hidden" : "flex")}>
        <div className="border-b px-3 py-1 lg:hidden">
          <Button variant="ghost" onClick={() => setHistoricoAberto(true)}>
            <History aria-hidden="true" /> Histórico
          </Button>
        </div>

        <div className="min-h-0 flex-1 overflow-y-auto">
          <div className="mx-auto max-w-6xl px-5 py-8 sm:px-8">
            {vazia && (
              <div className="max-w-2xl pt-4 sm:pt-12">
                <h1 className="text-4xl font-bold tracking-tight sm:text-5xl">O que você quer saber da lavoura?</h1>
                <p className="mt-4 text-lg text-muted-foreground">
                  Pergunte sobre soja, milho, café, cana e laranja, com base em publicações da Embrapa, ou sobre a
                  previsão do tempo nos seus talhões.
                </p>
                <ul className="mt-8 divide-y border-y">
                  {SUGESTOES.map((s, i) => (
                    <li
                      key={s.texto}
                      className="animate-in fade-in slide-in-from-bottom-3 fill-mode-both duration-500"
                      style={{ animationDelay: `${150 + i * 80}ms` }}
                    >
                      <button
                        type="button"
                        onClick={() => perguntar(s.texto, s.cultura)}
                        className="flex w-full cursor-pointer items-center gap-3 py-3 text-left text-lg font-semibold text-mata transition-colors hover:bg-brisa"
                      >
                        {s.cultura ? (
                          <Sprout className={cn("size-6 shrink-0", COR_CULTURA[s.cultura])} aria-hidden="true" />
                        ) : (
                          <CloudRain className="size-6 shrink-0 text-cana" aria-hidden="true" />
                        )}
                        {s.texto}
                      </button>
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {id !== null && !visivel && conversa.isLoading && (
              <p className="text-muted-foreground">Abrindo a conversa…</p>
            )}
            {conversa.error && !visivel && <Aviso>{mensagemDe(conversa.error)}</Aviso>}

            <div className="space-y-10">
              {mensagens.map((m) =>
                m.role === "user" ? (
                  <Pergunta key={m.id} texto={m.content} />
                ) : (
                  <Resposta key={m.id} texto={m.content} fontes={m.sources} status={m.status} />
                ),
              )}
              {visivel && (
                <>
                  <Pergunta texto={visivel.pergunta} />
                  <Resposta
                    key={visivel.envio}
                    texto={visivel.texto}
                    fontes={visivel.fontes}
                    status={visivel.status}
                  />
                </>
              )}
            </div>
            <div ref={fim} />
          </div>
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            perguntar(rascunho, cultura);
          }}
          className="border-t bg-card px-5 py-3 sm:px-8"
        >
          <div className="mx-auto max-w-6xl space-y-2">
            <Aviso>{erro}</Aviso>
            <div className="flex flex-wrap items-end gap-2 sm:flex-nowrap">
              <label className="max-sm:w-full">
                <span className="sr-only">Cultura</span>
                <select
                  value={cultura}
                  onChange={(e) => setCultura(e.target.value as Cultura | "")}
                  className="h-12 w-full rounded-lg border border-input bg-card px-3"
                >
                  <option value="">Todas as culturas</option>
                  {LISTA_CULTURAS.map((c) => (
                    <option key={c} value={c}>{CULTURAS[c]}</option>
                  ))}
                </select>
              </label>
              <label className="min-w-0 flex-1">
                <span className="sr-only">Sua pergunta</span>
                <textarea
                  value={rascunho}
                  onChange={(e) => setRascunho(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
                      e.preventDefault();
                      perguntar(rascunho, cultura);
                    }
                  }}
                  rows={1}
                  maxLength={500}
                  placeholder="Escreva sua pergunta"
                  className="block field-sizing-content max-h-40 min-h-12 w-full resize-none rounded-lg border border-input px-3 py-2.5 text-lg"
                />
              </label>
              {gerando ? (
                <Button type="button" className="h-12" disabled={id === null} onClick={parar}>
                  <Square className="fill-current" aria-hidden="true" /> Parar
                </Button>
              ) : (
                <Button type="submit" className="h-12" disabled={rascunho.trim().length < 3}>
                  <ArrowUp aria-hidden="true" /> Perguntar
                </Button>
              )}
            </div>
          </div>
        </form>
      </main>
    </div>
  );
}

function Pergunta({ texto }: { texto: string }) {
  return (
    <p className="animate-in fade-in slide-in-from-bottom-3 w-fit max-w-[42rem] rounded-lg rounded-bl-none bg-mata px-4 py-2.5 text-lg font-semibold whitespace-pre-wrap text-white">
      {texto}
    </p>
  );
}

const AVISOS: Partial<Record<StatusMensagem, string>> = {
  stopped: "Você parou esta resposta antes do fim.",
  failed: "A resposta foi interrompida por uma falha. Faça a pergunta de novo.",
};

function Resposta({ texto, fontes, status }: { texto: string; fontes: Fonte[]; status: StatusMensagem }) {
  const [ativa, setAtiva] = useState<number | null>(null);
  return (
    <div className="grid gap-x-12 gap-y-8 xl:grid-cols-[minmax(0,1fr)_22rem]">
      <div aria-live="polite" aria-busy={status === "generating"}>
        {texto && (
          <Prosa
            texto={texto}
            totalFontes={fontes.length}
            ativa={ativa}
            aoCitar={setAtiva}
            className="max-w-[42rem] text-lg leading-relaxed"
          />
        )}
        {status === "generating" && (
          <p className="mt-3 flex items-end gap-2 text-muted-foreground">
            <Consultando />
            {texto ? "Escrevendo…" : fontes.length ? "Lendo os trechos encontrados…" : "Consultando…"}
          </p>
        )}
        {AVISOS[status] && <p className="mt-3 font-semibold text-muted-foreground">{AVISOS[status]}</p>}
      </div>
      {fontes.length > 0 && (
        <div>
          <h2 className="mb-2 text-lg font-semibold">Fontes</h2>
          <Fontes fontes={fontes} ativa={ativa} aoEscolher={setAtiva} />
        </div>
      )}
    </div>
  );
}
