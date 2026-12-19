"use client";

import { ArrowLeft, Pencil, Plus, Trash2 } from "lucide-react";
import dynamic from "next/dynamic";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useState } from "react";
import useSWR, { useSWRConfig } from "swr";
import useSWRImmutable from "swr/immutable";
import { CalendarioSafras, FUNDO_CULTURA } from "@/components/calendario-safras";
import { Aviso, Campo } from "@/components/campo";
import { ConfirmarExclusao, Janela } from "@/components/janela";
import { Button } from "@/components/ui/button";
import { buscar, buscarTudo, enviar, mensagemDe } from "@/lib/api";
import { formatarData, hojeIso } from "@/lib/datas";
import { areaHa, cantosDe, cruzaASiMesmo, formatarHa, paraPoligono, type Ponto } from "@/lib/geo";
import { centroDoMunicipio } from "@/lib/ibge";
import { resumoDa } from "@/lib/safra";
import { CULTURAS, type Fazenda, type Safra, type Talhao } from "@/lib/tipos";
import { cn } from "@/lib/utils";
import { FormFazenda } from "./form-fazenda";
import { FormSafra } from "./form-safra";
import { Previsao } from "./previsao";

const Mapa = dynamic(() => import("./mapa"), {
  ssr: false,
  loading: () => <div className="size-full bg-muted" />,
});

type Desenho = { modo: "desenhar" | "editar"; cantos: Ponto[]; nome: string };
type Aberta =
  | { tipo: "editar-fazenda" | "excluir-fazenda" | "excluir-talhao" | "nova-safra" }
  | { tipo: "editar-safra" | "excluir-safra"; safra: Safra };

const SEM_TALHOES: Talhao[] = [];

export function PainelFazenda() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { mutate } = useSWRConfig();
  const base = `/farms/${id}`;

  const fazenda = useSWR(base, buscar<Fazenda>);
  const talhoes = useSWR(`${base}/fields`, buscarTudo<Talhao>);
  const lista = talhoes.data ?? SEM_TALHOES;

  const chaveSafras = talhoes.data ? [`${base}/safras`, ...lista.map((t) => t.id)] : null;
  const safras = useSWR(chaveSafras, async ([, ...ids]) =>
    (await Promise.all(ids.map((t) => buscarTudo<Safra>(`${base}/fields/${t}/seasons`)))).flat(),
  );
  const safrasDe = (talhao: number) =>
    (safras.data ?? [])
      .filter((s) => s.field_id === talhao)
      .sort((a, b) => b.planting_date.localeCompare(a.planting_date));

  const semTalhoes = talhoes.data?.length === 0;
  const municipio = useSWRImmutable(
    semTalhoes && fazenda.data ? ["centro", fazenda.data.state, fazenda.data.municipality] : null,
    ([, uf, nome]) => centroDoMunicipio(uf, nome),
  );

  const [selecionado, setSelecionado] = useState<number | null>(null);
  const [desenho, setDesenho] = useState<Desenho | null>(null);
  const [aberta, setAberta] = useState<Aberta | null>(null);
  const [erro, setErro] = useState("");
  const [salvando, setSalvando] = useState(false);
  const talhao = lista.find((t) => t.id === selecionado);
  const fechar = () => setAberta(null);

  if (fazenda.error) {
    return (
      <main className="space-y-4 p-8">
        <Aviso>{mensagemDe(fazenda.error)}</Aviso>
        <Link href="/app/fazendas" className="font-semibold text-mata underline">Ver todas as fazendas</Link>
      </main>
    );
  }
  if (!fazenda.data) return <p className="p-8 text-muted-foreground">Abrindo a fazenda…</p>;

  const hoje = hojeIso();
  const cruzado = !!desenho && cruzaASiMesmo(desenho.cantos);

  function comecarDesenho(modo: Desenho["modo"]) {
    setErro("");
    setDesenho(
      modo === "editar" && talhao
        ? { modo, cantos: cantosDe(talhao.geometry), nome: talhao.name }
        : { modo: "desenhar", cantos: [], nome: "" },
    );
    if (modo === "desenhar") setSelecionado(null);
  }

  async function salvarDesenho() {
    if (!desenho) return;
    setSalvando(true);
    setErro("");
    try {
      const editado = desenho.modo === "editar" ? talhao : undefined;
      const corpo = {
        name: desenho.nome,
        geometry: paraPoligono(desenho.cantos, editado?.geometry.coordinates.slice(1)),
      };
      const salvo = editado
        ? await enviar<Talhao>("PATCH", `${base}/fields/${editado.id}`, corpo)
        : await enviar<Talhao>("POST", `${base}/fields`, corpo);
      await talhoes.mutate();
      mutate(`${base}/forecast`);
      setDesenho(null);
      setSelecionado(salvo.id);
    } catch (e) {
      setErro(mensagemDe(e));
    } finally {
      setSalvando(false);
    }
  }

  return (
    <main className="flex h-full flex-col max-lg:overflow-y-auto lg:flex-row">
      <div className="flex min-w-0 shrink-0 flex-col lg:flex-1 lg:shrink">
        <div className="relative h-[52svh] lg:h-auto lg:min-h-0 lg:flex-1">
          <Mapa
            talhoes={lista}
            selecionado={selecionado}
            centro={municipio.data ?? null}
            modo={desenho?.modo ?? "ver"}
            cantos={desenho?.cantos ?? []}
            aoSelecionar={setSelecionado}
            aoMudarCantos={(cantos) => setDesenho((d) => d && { ...d, cantos })}
          />
          {desenho && (
            <p className="pointer-events-none absolute top-3 left-1/2 w-max max-w-[90%] -translate-x-1/2 rounded-lg bg-white px-4 py-2 text-center font-semibold shadow-lg">
              {desenho.modo === "desenhar" && desenho.cantos.length < 3
                ? "Toque no mapa em cada canto do talhão"
                : `Cerca de ${formatarHa(areaHa(desenho.cantos))}`}
            </p>
          )}
        </div>
        {lista.length > 0 && !desenho && (
          <section className="max-h-72 overflow-y-auto border-t px-4 pt-3 max-lg:order-last" aria-label="Calendário de safras">
            <CalendarioSafras
              linhas={lista.map((t) => ({
                id: t.id,
                nome: t.name,
                detalhe: formatarHa(t.area_ha),
                safras: safrasDe(t.id),
              }))}
              hoje={hoje}
              selecionada={selecionado}
              aoSelecionar={setSelecionado}
            />
          </section>
        )}
      </div>

      <aside className="shrink-0 space-y-6 p-5 lg:w-96 lg:overflow-y-auto lg:border-l">
        {desenho ? (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              salvarDesenho();
            }}
            className="space-y-4"
          >
            <h1 className="text-2xl font-bold">{desenho.modo === "desenhar" ? "Desenhar talhão" : "Editar talhão"}</h1>
            <p className="text-muted-foreground">
              Arraste os cantos para ajustar e os pontos brancos para criar outros. Toque em um canto para removê-lo.
            </p>
            <Campo
              rotulo="Nome do talhão"
              value={desenho.nome}
              onChange={(e) => setDesenho({ ...desenho, nome: e.target.value })}
              required
              maxLength={120}
            />
            <Aviso>{cruzado ? "As bordas do talhão se cruzam. Ajuste os cantos." : erro}</Aviso>
            <div className="flex flex-wrap gap-2">
              <Button type="submit" disabled={salvando || cruzado || desenho.cantos.length < 3 || !desenho.nome.trim()}>
                Salvar talhão
              </Button>
              {desenho.modo === "desenhar" && (
                <Button
                  variant="outline"
                  disabled={!desenho.cantos.length}
                  onClick={() => setDesenho({ ...desenho, cantos: desenho.cantos.slice(0, -1) })}
                >
                  Desfazer ponto
                </Button>
              )}
              <Button variant="ghost" onClick={() => setDesenho(null)}>Cancelar</Button>
            </div>
          </form>
        ) : talhao ? (
          <>
            <div>
              <Button variant="ghost" size="sm" className="-ml-3" onClick={() => setSelecionado(null)}>
                <ArrowLeft aria-hidden="true" /> {fazenda.data.name}
              </Button>
              <h1 className="mt-2 text-3xl font-bold">{talhao.name}</h1>
              <p className="text-xl">{formatarHa(talhao.area_ha)}</p>
              <div className="mt-3 flex flex-wrap gap-2">
                <Button variant="outline" size="sm" onClick={() => comecarDesenho("editar")}>
                  <Pencil aria-hidden="true" /> Editar talhão
                </Button>
                <Button variant="ghost" size="sm" onClick={() => setAberta({ tipo: "excluir-talhao" })}>
                  <Trash2 aria-hidden="true" /> Excluir
                </Button>
              </div>
            </div>
            <section>
              <div className="flex items-center justify-between">
                <h2 className="text-xl font-bold">Safras</h2>
                <Button size="sm" onClick={() => setAberta({ tipo: "nova-safra" })}>
                  <Plus aria-hidden="true" /> Registrar safra
                </Button>
              </div>
              {safras.error && <Aviso>{mensagemDe(safras.error)}</Aviso>}
              {safras.data && safrasDe(talhao.id).length === 0 && (
                <p className="mt-3 text-muted-foreground">
                  Registre a safra com a data do plantio e a previsão de colheita para acompanhá-la no calendário.
                </p>
              )}
              <ul className="mt-3 divide-y border-y empty:hidden">
                {safrasDe(talhao.id).map((s) => (
                  <li key={s.id} className="flex items-start gap-3 py-3">
                    <span aria-hidden="true" className={cn("mt-1.5 size-3.5 shrink-0 rounded-sm", FUNDO_CULTURA[s.crop])} />
                    <div className="min-w-0 flex-1">
                      <p className="font-semibold">{CULTURAS[s.crop]}</p>
                      <p>{resumoDa(s, hoje)}</p>
                      <p className="text-sm text-muted-foreground">Plantio em {formatarData(s.planting_date)}</p>
                    </div>
                    <Button variant="ghost" size="icon-sm" aria-label={`Editar safra de ${CULTURAS[s.crop]}`} onClick={() => setAberta({ tipo: "editar-safra", safra: s })}>
                      <Pencil />
                    </Button>
                    <Button variant="ghost" size="icon-sm" aria-label={`Excluir safra de ${CULTURAS[s.crop]}`} onClick={() => setAberta({ tipo: "excluir-safra", safra: s })}>
                      <Trash2 />
                    </Button>
                  </li>
                ))}
              </ul>
            </section>
          </>
        ) : (
          <>
            <div>
              <Link href="/app/fazendas" className="inline-flex h-9 items-center gap-1.5 text-sm font-semibold hover:underline">
                <ArrowLeft className="size-4" aria-hidden="true" /> Fazendas
              </Link>
              <h1 className="mt-2 text-3xl font-bold">{fazenda.data.name}</h1>
              <p className="text-muted-foreground">{fazenda.data.municipality}, {fazenda.data.state}</p>
              <div className="mt-3 flex flex-wrap gap-2">
                <Button variant="outline" size="sm" onClick={() => setAberta({ tipo: "editar-fazenda" })}>
                  <Pencil aria-hidden="true" /> Editar fazenda
                </Button>
                <Button variant="ghost" size="sm" onClick={() => setAberta({ tipo: "excluir-fazenda" })}>
                  <Trash2 aria-hidden="true" /> Excluir
                </Button>
              </div>
            </div>
            <section>
              <h2 className="mb-3 text-xl font-bold">Previsão do tempo</h2>
              <Previsao fazendaId={fazenda.data.id} />
            </section>
            <section>
              <div className="flex items-center justify-between">
                <h2 className="text-xl font-bold">Talhões</h2>
                <Button variant="ipe" size="sm" onClick={() => comecarDesenho("desenhar")}>
                  <Plus aria-hidden="true" /> Desenhar talhão
                </Button>
              </div>
              {talhoes.error && <Aviso>{mensagemDe(talhoes.error)}</Aviso>}
              {semTalhoes && (
                <p className="mt-3 text-muted-foreground">
                  Aproxime o mapa até a sua fazenda e desenhe o primeiro talhão. A área em hectares é calculada sozinha.
                </p>
              )}
              {lista.length > 0 && (
                <>
                  <ul className="mt-3 divide-y border-y">
                    {lista.map((t) => (
                      <li key={t.id}>
                        <button
                          type="button"
                          onClick={() => setSelecionado(t.id)}
                          className="flex w-full cursor-pointer justify-between gap-3 px-1 py-3 text-left hover:bg-muted"
                        >
                          <span className="truncate font-semibold">{t.name}</span>
                          <span className="shrink-0">{formatarHa(t.area_ha)}</span>
                        </button>
                      </li>
                    ))}
                  </ul>
                  <p className="mt-3 flex justify-between px-1 font-semibold">
                    <span>Área total</span>
                    <span>{formatarHa(lista.reduce((s, t) => s + t.area_ha, 0))}</span>
                  </p>
                </>
              )}
            </section>
          </>
        )}
      </aside>

      <Janela titulo="Editar fazenda" aberta={aberta?.tipo === "editar-fazenda"} aoFechar={fechar}>
        <FormFazenda
          fazenda={fazenda.data}
          aoSalvar={(f) => {
            fazenda.mutate(f, { revalidate: false });
            mutate("/farms");
            mutate(`${base}/forecast`);
            fechar();
          }}
        />
      </Janela>
      <ConfirmarExclusao
        titulo={`Excluir ${fazenda.data.name}?`}
        consequencia="Os talhões e as safras desta fazenda também serão excluídos. Não dá para desfazer."
        acao="Excluir fazenda"
        aberta={aberta?.tipo === "excluir-fazenda"}
        aoFechar={fechar}
        aoConfirmar={async () => {
          await enviar("DELETE", base);
          mutate("/farms");
          router.replace("/app/fazendas");
        }}
      />
      {talhao && (
        <>
          <ConfirmarExclusao
            titulo={`Excluir ${talhao.name}?`}
            consequencia="As safras deste talhão também serão excluídas. Não dá para desfazer."
            acao="Excluir talhão"
            aberta={aberta?.tipo === "excluir-talhao"}
            aoFechar={fechar}
            aoConfirmar={async () => {
              await enviar("DELETE", `${base}/fields/${talhao.id}`);
              setAberta(null);
              setSelecionado(null);
              await talhoes.mutate();
              mutate(`${base}/forecast`);
            }}
          />
          <Janela
            titulo={aberta?.tipo === "editar-safra" ? "Editar safra" : "Registrar safra"}
            aberta={aberta?.tipo === "nova-safra" || aberta?.tipo === "editar-safra"}
            aoFechar={fechar}
          >
            <FormSafra
              caminho={`${base}/fields/${talhao.id}/seasons`}
              safra={aberta?.tipo === "editar-safra" ? aberta.safra : undefined}
              aoSalvar={() => {
                safras.mutate();
                fechar();
              }}
            />
          </Janela>
          <ConfirmarExclusao
            titulo="Excluir esta safra?"
            consequencia="Ela sai do calendário do talhão. Não dá para desfazer."
            acao="Excluir safra"
            aberta={aberta?.tipo === "excluir-safra"}
            aoFechar={fechar}
            aoConfirmar={async () => {
              if (aberta?.tipo !== "excluir-safra") return;
              await enviar("DELETE", `${base}/fields/${talhao.id}/seasons/${aberta.safra.id}`);
              await safras.mutate();
            }}
          />
        </>
      )}
    </main>
  );
}
