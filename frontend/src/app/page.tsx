import Image from "next/image";
import Link from "next/link";
import { Acervo } from "@/components/landing/acervo";
import { ExemploResposta } from "@/components/landing/exemplo-resposta";
import { PerguntasFrequentes } from "@/components/landing/perguntas-frequentes";
import { SimuladorSafra } from "@/components/landing/simulador-safra";
import { TalhaoVivo } from "@/components/landing/talhao-vivo";
import { Topo } from "@/components/landing/topo";
import { VoltarAoTopo } from "@/components/landing/voltar-ao-topo";
import { buttonVariants } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import lavoura from "../../public/imagens/lavoura-brasnorte.webp";
import telaCelular from "../../public/imagens/tela-inicio-celular.webp";
import telaFazenda from "../../public/imagens/tela-fazenda.webp";

const PERGUNTAS = [
  {
    p: "As respostas são da Embrapa?",
    r: "O conteúdo vem de publicações técnicas da Embrapa, abertas ao público. O AgroIA é um projeto independente, sem vínculo com a Embrapa, e quem redige a resposta é um modelo de inteligência artificial. Por isso cada afirmação traz a fonte, para você conferir.",
  },
  {
    p: "Posso seguir a dose ou o produto que aparecer na resposta?",
    r: "Confira antes. Registros mudam, e a publicação pode ter alguns anos. A resposta informa o ano da fonte e orienta a consultar o registro atual no Agrofit. Para aplicar defensivos, siga a receita de um agrônomo.",
  },
  {
    p: "E se a minha cultura não estiver na lista?",
    r: "Hoje o acervo cobre soja, milho, café, cana e laranja. Fora delas, o mais provável é a resposta dizer que não encontrou informação.",
  },
  {
    p: "As respostas levam em conta os meus talhões?",
    r: "Sim. Quando você cita um talhão, o assistente consulta a safra em andamento e a previsão do tempo no local. Textura, pH e fertilidade do solo ele não conhece.",
  },
  {
    p: "Quem vê os dados da minha fazenda?",
    r: "Só a sua conta. Fazendas, talhões, safras e conversas não aparecem para outros usuários.",
  },
];

const CREDITOS = [
  ["Satélite: Sentinel-2 cloudless 2016, EOX IT Services (contém dados Copernicus Sentinel modificados), CC BY 4.0", "https://s2maps.eu"],
  ["Lavoura e soja: Marcelo Camargo/Agência Brasil, CC BY 3.0 BR", "https://commons.wikimedia.org/wiki/File:SojaBrasnorte.jpg"],
  ["Milho: Carlos Ebert, CC BY 2.0", "https://commons.wikimedia.org/wiki/File:Corn_field_(16394545545).jpg"],
  ["Café: Bernard Gagnon, CC BY-SA 4.0", "https://commons.wikimedia.org/wiki/File:Coffee_berries_in_Hacienda_Guayabal,_Colombia.jpg"],
  ["Cana: José Reynaldo da Fonseca, CC BY 2.5", "https://commons.wikimedia.org/wiki/File:Faz_S_Sofia_canavial_090607_REFON.JPG"],
  ["Laranja: Zeynel Cebeci, CC BY-SA 3.0", "https://commons.wikimedia.org/wiki/File:Local_Orange_Variety_of_Kozan_-_Kozan_Yerli_Portakal_04.jpg"],
];

const LARGURA = "mx-auto w-full max-w-[90rem] px-4 sm:px-8 lg:px-16";
const CABECA = "mb-12 grid gap-x-8 gap-y-4 lg:mb-16 lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)] lg:items-end";

const NUMEROS = [
  ["25", "publicações técnicas da Embrapa no acervo"],
  ["5", "culturas: soja, milho, café, cana e laranja"],
  ["7", "dias de previsão do tempo em cada fazenda"],
];

export default function Landing() {
  return (
    <div className="sebe bg-background text-foreground">
      <Topo />
      <VoltarAoTopo />
      <header className="relative isolate flex min-h-[min(100svh,66rem)] flex-col justify-end overflow-hidden">
        <Image
          src={lavoura}
          alt="Lavoura verde até o horizonte em Brasnorte, Mato Grosso, sob um céu de nuvens"
          fill
          preload
          sizes="100vw"
          className="-z-20 object-cover object-[62%_100%]"
        />
        {/* escurece o céu sob o menu e a lavoura sob o texto; o horizonte fica limpo */}
        <div
          aria-hidden="true"
          className="absolute inset-0 -z-10 max-sm:bg-[linear-gradient(to_bottom,color-mix(in_srgb,var(--sebe-funda)_78%,transparent),transparent_18%,color-mix(in_srgb,var(--sebe-funda)_72%,transparent)_38%,color-mix(in_srgb,var(--sebe-funda)_62%,transparent)_80%,var(--sebe))] sm:bg-[linear-gradient(to_bottom,color-mix(in_srgb,var(--sebe-funda)_78%,transparent),transparent_26%,transparent_42%,color-mix(in_srgb,var(--sebe-funda)_46%,transparent)_56%,color-mix(in_srgb,var(--sebe-funda)_52%,transparent)_82%,var(--sebe))]"
        />
        <div className={cn(LARGURA, "pt-40 pb-12")}>
          <h1 className="max-w-[22ch] text-display">Sua lavoura no mapa, suas dúvidas com fonte</h1>
          <p className="mt-5 max-w-[75ch] text-lead">
            Desenhe talhões, registre safras e tire dúvidas em publicações da Embrapa.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Link href="/criar-conta" className={buttonVariants({ variant: "broto", size: "lg" })}>
              Criar conta
            </Link>
            <a
              href="#exemplo"
              className={cn(
                buttonVariants({ variant: "outline", size: "lg" }),
                "border-broto bg-transparent text-broto hover:bg-broto hover:text-sebe-funda",
              )}
            >
              Ver uma resposta
            </a>
          </div>
        </div>
      </header>

      <main>
        <section aria-label="O AgroIA em números" className={cn(LARGURA, "pt-10 pb-20 lg:pt-16 lg:pb-28")}>
          <dl className="grid border-t border-broto sm:grid-cols-3">
            {NUMEROS.map(([numero, legenda], i) => (
              <div
                key={numero}
                className={cn(
                  "flex flex-col-reverse justify-end gap-3 py-8 max-sm:border-b sm:px-8 lg:px-12 lg:py-12",
                  i === 0 ? "sm:pl-0 lg:pl-0" : "sm:border-l",
                )}
              >
                <dt className="max-w-[26ch] text-lg leading-snug text-muted-foreground">{legenda}</dt>
                <dd className={cn("font-heading text-[6rem] leading-none lining-nums lg:text-[10rem]", i === 0 && "text-broto")}>
                  {numero}
                </dd>
              </div>
            ))}
          </dl>
        </section>

        <section className="relative">
          <div className="inset-y-0 left-0 z-10 flex items-center lg:pointer-events-none lg:absolute lg:pb-13 lg:pl-[max(4rem,calc((100%-90rem)/2+4rem))]">
            <div className="max-w-[31rem] bg-background px-4 pb-10 sm:px-8 lg:pointer-events-auto lg:p-12">
              <h2 className="text-secao">Desenhe o talhão sobre a imagem de satélite</h2>
              <p className="mt-5 text-lead text-muted-foreground">
                A área em hectares sai na hora. Arraste os cantos deste talhão, no oeste da Bahia, e escolha a cultura.
              </p>
            </div>
          </div>
          <TalhaoVivo />
        </section>

        <section id="exemplo" className="creme bg-background text-foreground">
          <div className={cn(LARGURA, "py-20 lg:py-32")}>
            <div className={CABECA}>
              <h2 className="text-secao">Confira a resposta na própria publicação</h2>
              <p className="max-w-[48ch] text-lead text-muted-foreground">
                Os números no texto levam ao trecho usado, e de lá você abre o PDF na página certa.
              </p>
            </div>
            <ExemploResposta />
          </div>
        </section>

        <section id="clima" className={cn(LARGURA, "py-20 lg:py-36")}>
          <div className={CABECA}>
            <h2 className="text-secao">A fazenda inteira, com a previsão do tempo, em uma tela</h2>
            <p className="max-w-[48ch] text-lead text-muted-foreground">
              O assistente consulta os mesmos dados. Pergunte se vai chover no talhão ou qual o melhor dia para pulverizar.
            </p>
          </div>
          <div className="grid items-end gap-8 sm:grid-cols-[minmax(0,10fr)_minmax(0,3fr)]">
            <Image
              src={telaFazenda}
              alt="Tela de uma fazenda de exemplo no AgroIA: talhões sobre a imagem de satélite, calendário de safras e previsão de 7 dias"
              sizes="(min-width: 640px) 75vw, 100vw"
              className="h-auto w-full outline -outline-offset-1 outline-creme/10 max-sm:hidden"
            />
            <Image
              src={telaCelular}
              alt="O painel inicial do AgroIA no celular, com a previsão de 7 dias"
              sizes="(min-width: 640px) 22vw, 100vw"
              className="h-auto w-full outline -outline-offset-1 outline-creme/10"
            />
          </div>
        </section>

        <section id="acervo" className="bg-sebe-funda">
          <div className={cn(LARGURA, "py-20 lg:py-32")}>
            <div className={CABECA}>
              <h2 className="text-secao">25 publicações, cinco culturas</h2>
              <p className="max-w-[48ch] text-lead text-muted-foreground">
                A busca acontece só neste acervo, de 2012 a 2026. Se a resposta não estiver nele, o AgroIA avisa.
              </p>
            </div>
            <Acervo />
          </div>
        </section>

        <section id="safras" className={cn(LARGURA, "py-20 lg:py-36")}>
          <div className={CABECA}>
            <h2 className="text-secao">Cada talhão com sua safra, do plantio à colheita</h2>
            <p className="max-w-[48ch] text-lead text-muted-foreground">
              O calendário mostra quanto falta em cada talhão. Arraste o controle nesta fazenda de exemplo.
            </p>
          </div>
          <SimuladorSafra />
        </section>

        <section className={cn(LARGURA, "grid gap-x-8 gap-y-10 border-t py-20 lg:grid-cols-[minmax(0,4fr)_minmax(0,8fr)] lg:py-32")}>
          <h2 className="text-secao">Antes de usar</h2>
          <PerguntasFrequentes itens={PERGUNTAS} />
        </section>
      </main>

      <footer className="overflow-hidden bg-sebe-funda">
        <div className={cn(LARGURA, "pt-20 lg:pt-32")}>
          <div className="flex flex-wrap items-end justify-between gap-x-12 gap-y-8">
            <div>
              <h2 className="max-w-[18ch] text-secao">Comece pelo primeiro talhão</h2>
              <p className="mt-5 text-lead text-muted-foreground">Para criar a conta, bastam e-mail e senha.</p>
            </div>
            <Link href="/criar-conta" className={buttonVariants({ variant: "broto", size: "lg" })}>
              Criar conta
            </Link>
          </div>
          <div className="mt-16 grid gap-x-8 gap-y-5 border-t pt-8 text-muted-foreground lg:grid-cols-2">
            <p className="max-w-[60ch]">
              Projeto independente, sem vínculo com a Embrapa. As respostas são geradas por inteligência artificial e não
              substituem a orientação de um agrônomo.
            </p>
            <details data-credits>
              <summary className="w-fit cursor-pointer font-semibold text-foreground">Créditos das imagens</summary>
              <ul className="mt-3 space-y-1.5 text-sm">
                {CREDITOS.map(([texto, url]) => (
                  <li key={url}>
                    <a href={url} target="_blank" rel="noreferrer" className="underline-offset-2 hover:underline">{texto}</a>
                  </li>
                ))}
                <li>Satélite na tela da fazenda: Esri, Maxar, Earthstar Geographics.</li>
                <li>As imagens foram recortadas e redimensionadas.</li>
              </ul>
            </details>
          </div>
          <p aria-hidden="true" className="-mb-[0.12em] pt-10 text-center font-heading text-mast whitespace-nowrap">
            AgroIA
          </p>
        </div>
      </footer>
    </div>
  );
}
