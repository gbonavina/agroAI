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
  type Conversa,
  type ConversaCompleta,
  type Cultura,
  type Fonte,
  type Pagina,
  type StatusMensagem,
} from "@/lib/tipos";
import { cn } from "@/lib/utils";
import { AcoesConversa } from "./acoes-conversa";
import { EscolhaCultura } from "./escolha-cultura";

const POR_PAGINA = 30;

const SUGESTOES: { texto: string; cultura: Cultura | "" }[] = [
  { texto: "Vai chover nos meus talhões esta semana?", cultura: "" },
  { texto: "Como controlar a broca-do-café?", cultura: "cafe" },
  { texto: "Como manejar a cigarrinha-do-milho?", cultura: "milho" },
  { texto: "Quais nematoides mais atacam a soja?", cultura: "soja" },
  { texto: "Como prevenir o greening no pomar?", cultura: "laranja" },
];

const COR_CULTURA: Record<Cultura, string> = {
  soja: "var(--soja)",
  milho: "var(--milho)",
  cafe: "var(--cafe)",
  cana: "var(--cana)",
  laranja: "var(--laranja)",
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
                className={cn("flex items-center gap-1 rounded-[1rem] pr-1 transition-colors hover:bg-brisa", c.id === id && "bg-brisa")}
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

      <main
        className={cn(
          "relative isolate min-w-0 flex-1 overflow-hidden bg-background text-foreground lg:block",
          historicoAberto && "hidden",
        )}
      >
        {/* um pouco de cor atrás do campo de vidro */}
        <div
          aria-hidden="true"
          className="absolute inset-x-0 bottom-0 -z-10 h-72 bg-[radial-gradient(50%_100%_at_50%_100%,color-mix(in_oklab,var(--mata)_26%,transparent),transparent)]"
        />

        <button
          type="button"
          onClick={() => setHistoricoAberto(true)}
          className="vidro absolute top-3 left-3 z-20 inline-flex h-11 cursor-pointer items-center gap-2 rounded-full px-4 font-semibold lg:hidden"
        >
          <History className="size-4" aria-hidden="true" /> Histórico
        </button>

        <div className="h-full overflow-y-auto">
          {/* o espaço embaixo é o do campo, que flutua sobre a conversa */}
          <div className="mx-auto max-w-6xl px-4 pt-20 pb-52 sm:px-8 lg:pt-10">
            {vazia && (
              <div className="mx-auto max-w-3xl sm:pt-6">
                <h1 className="text-4xl leading-tight sm:text-[3.5rem] sm:leading-[1.12]">O que você quer saber da lavoura?</h1>
                <p className="mt-4 max-w-[60ch] text-lg text-muted-foreground">
                  Pergunte sobre soja, milho, café, cana e laranja, com base em publicações da Embrapa, ou sobre a
                  previsão do tempo nos seus talhões.
                </p>
                <ul className="mt-8 flex flex-wrap gap-2.5">
                  {SUGESTOES.map((s, i) => (
                    <li
                      key={s.texto}
                      className="animate-in fade-in slide-in-from-bottom-3 fill-mode-both duration-500"
                      style={{ animationDelay: `${150 + i * 80}ms` }}
                    >
                      <button
                        type="button"
                        onClick={() => perguntar(s.texto, s.cultura)}
                        className="vidro flex min-h-12 cursor-pointer items-center gap-2.5 rounded-[1.5rem] px-5 py-2.5 text-left leading-snug font-semibold transition-[border-color,color] duration-150 hover:border-mata hover:text-link active:translate-y-px"
                      >
                        {s.cultura ? (
                          <Sprout className="size-5 shrink-0" style={{ color: COR_CULTURA[s.cultura] }} aria-hidden="true" />
                        ) : (
                          <CloudRain className="size-5 shrink-0 text-cana" aria-hidden="true" />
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
            <div ref={fim} className="scroll-mb-48" />
          </div>
        </div>

        {!vazia && (
          // apaga o texto que sobraria entre o campo e a borda da tela
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-x-0 bottom-0 z-10 h-14 bg-linear-to-t from-background to-transparent"
          />
        )}
        <div className="pointer-events-none absolute inset-x-0 bottom-0 z-10 mx-auto max-w-6xl px-3 pb-3 sm:px-8 sm:pb-6">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              perguntar(rascunho, cultura);
            }}
            className={cn(
              "vidro pointer-events-auto max-w-3xl rounded-[1.75rem] p-2 transition-[border-color] duration-150 focus-within:border-ring",
              vazia && "mx-auto",
            )}
          >
            {erro && <div className="mb-1 overflow-hidden rounded-[1.25rem] bg-card"><Aviso>{erro}</Aviso></div>}
            <label className="block">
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
                placeholder="Pergunte sobre a lavoura"
                // a borda do campo inteiro já mostra o foco
                className="block field-sizing-content max-h-40 min-h-12 w-full resize-none bg-transparent px-4 py-2.5 text-lg outline-none placeholder:text-muted-foreground"
              />
            </label>
            <div className="flex items-center justify-between gap-2">
              <EscolhaCultura valor={cultura} aoMudar={setCultura} />
              {gerando ? (
                <Button type="button" size="icon" aria-label="Parar" title="Parar" disabled={id === null} onClick={parar}>
                  <Square className="size-3.5 fill-current" aria-hidden="true" />
                </Button>
              ) : (
                <Button type="submit" size="icon" aria-label="Perguntar" title="Perguntar" disabled={rascunho.trim().length < 3}>
                  <ArrowUp className="size-5" aria-hidden="true" />
                </Button>
              )}
            </div>
          </form>
        </div>
      </main>
    </div>
  );
}

/** Balão à direita, na mesma largura do campo de digitar; a resposta fica à esquerda. */
function Pergunta({ texto }: { texto: string }) {
  return (
    <div className="flex max-w-3xl justify-end pl-10 sm:pl-24">
      <p className="animate-in fade-in slide-in-from-bottom-3 min-w-0 rounded-[1.5rem] rounded-br-[0.375rem] bg-sebe px-5 py-3 text-lg font-semibold wrap-break-word whitespace-pre-wrap text-creme">
        <span className="sr-only">Você: </span>
        {texto}
      </p>
    </div>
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
