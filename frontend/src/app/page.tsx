import Image from "next/image";
import Link from "next/link";
import { Acervo } from "@/components/landing/acervo";
import { ExemploResposta } from "@/components/landing/exemplo-resposta";
import { PerguntasFrequentes } from "@/components/landing/perguntas-frequentes";
import { SimuladorSafra } from "@/components/landing/simulador-safra";
import { TalhaoVivo } from "@/components/landing/talhao-vivo";
import { Topo } from "@/components/landing/topo";
import { VoltarAoTopo } from "@/components/landing/voltar-ao-topo";
import { Marca } from "@/components/marca";
import { buttonVariants } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import lavoura from "../../public/imagens/lavoura-brasnorte.webp";
import painel from "../../public/imagens/painel-clima.webp";
import painelCelular from "../../public/imagens/painel-clima-celular.webp";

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
const TITULO = "text-secao font-bold";

export default function Landing() {
  return (
    <>
      <Topo />
      <VoltarAoTopo />
      <header className="escuro relative isolate flex min-h-[min(100svh,64rem)] flex-col justify-end overflow-hidden bg-mata-funda text-folha">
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
          className="absolute inset-0 -z-10 bg-[linear-gradient(to_bottom,color-mix(in_srgb,var(--mata-funda)_72%,transparent),transparent_20%,transparent_46%,color-mix(in_srgb,var(--mata-funda)_38%,transparent)_56%,color-mix(in_srgb,var(--mata-funda)_48%,transparent)_86%,var(--mata-funda))]"
        />
        <div className={cn(LARGURA, "pt-40 pb-12")}>
          <h1 className="max-w-[22ch] text-display font-bold">Sua lavoura no mapa, suas dúvidas com fonte</h1>
          <p className="mt-5 max-w-[44ch] text-lead">
            Desenhe talhões, registre safras e tire dúvidas em publicações da Embrapa.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Link href="/criar-conta" className={buttonVariants({ variant: "ipe", size: "lg" })}>
              Criar conta
            </Link>
            <a
              href="#exemplo"
              className={cn(
                buttonVariants({ variant: "outline", size: "lg" }),
                "border-folha/60 bg-transparent hover:bg-folha hover:text-mata",
              )}
            >
              Ver uma resposta
            </a>
          </div>
        </div>
      </header>

      <main>
        <section className="escuro bg-mata-funda text-folha">
          <div className="grid lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
            <div className="flex flex-col justify-center px-4 py-16 sm:px-8 lg:py-24 lg:pr-16 lg:pl-[max(4rem,calc((100vw-90rem)/2+4rem))]">
              <h2 className={TITULO}>Desenhe o talhão sobre a imagem de satélite</h2>
              <p className="mt-5 max-w-[42ch] text-lead">
                A área em hectares sai na hora. Arraste os cantos deste talhão, no oeste da Bahia, e escolha a cultura.
              </p>
            </div>
            <TalhaoVivo />
          </div>
        </section>

        <section id="exemplo" className={cn(LARGURA, "py-20 lg:py-36")}>
          <div className="mb-10 grid gap-x-8 gap-y-4 lg:mb-14 lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)] lg:items-end">
            <h2 className={TITULO}>Confira a resposta na própria publicação</h2>
            <p className="max-w-[48ch] text-lead text-muted-foreground">
              Os números no texto levam ao trecho usado, e de lá você abre o PDF na página certa.
            </p>
          </div>
          <ExemploResposta />
        </section>

        <section id="clima" className="bg-brisa">
          <div className={cn(LARGURA, "grid items-center gap-x-16 gap-y-10 py-20 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)] lg:py-30")}>
            <div>
              <h2 className={TITULO}>A previsão do tempo de cada fazenda</h2>
              <p className="mt-5 max-w-[44ch] text-lead">
                Chuva, máxima e mínima para 7 dias, no ponto onde estão os seus talhões.
              </p>
              <p className="mt-4 max-w-[44ch] text-lead">
                O assistente consulta os mesmos dados. Pergunte se vai chover no talhão ou qual o melhor dia para pulverizar.
              </p>
            </div>
            <Image
              src={painel}
              alt="Painel do AgroIA com a previsão de 7 dias de duas fazendas de exemplo"
              sizes="(min-width: 1024px) 55vw, 100vw"
              className="h-auto w-full max-sm:hidden"
            />
            <Image
              src={painelCelular}
              alt="Painel do AgroIA no celular com a previsão de 7 dias de uma fazenda de exemplo"
              sizes="100vw"
              className="h-auto w-full sm:hidden"
            />
          </div>
        </section>

        <section id="acervo" className={cn(LARGURA, "py-20 lg:py-36")}>
          <h2 className={TITULO}>25 publicações, cinco culturas</h2>
          <p className="mt-5 mb-10 max-w-[60ch] text-lead text-muted-foreground">
            A busca acontece só neste acervo, de 2012 a 2026. Se a resposta não estiver nele, o AgroIA avisa.
          </p>
          <Acervo />
        </section>

        <section id="safras" className="escuro bg-mata text-folha">
          <div className={cn(LARGURA, "py-20 lg:py-30")}>
            <div className="mb-10 grid gap-x-8 gap-y-4 lg:mb-14 lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)] lg:items-end">
              <h2 className={TITULO}>Cada talhão com sua safra, do plantio à colheita</h2>
              <p className="max-w-[48ch] text-lead">
                O calendário mostra quanto falta em cada talhão. Arraste o controle nesta fazenda de exemplo.
              </p>
            </div>
            <SimuladorSafra />
          </div>
        </section>

        <section className={cn(LARGURA, "grid gap-x-8 gap-y-10 py-20 lg:grid-cols-[minmax(0,4fr)_minmax(0,8fr)] lg:py-36")}>
          <h2 className={TITULO}>Antes de usar</h2>
          <PerguntasFrequentes itens={PERGUNTAS} />
        </section>
      </main>

      <footer className="escuro bg-mata-funda text-folha">
        <div className={cn(LARGURA, "pt-20 pb-10 lg:pt-30")}>
          <div className="flex flex-wrap items-end justify-between gap-x-12 gap-y-8">
            <div>
              <h2 className="max-w-[16ch] text-display font-bold">Comece pelo primeiro talhão</h2>
              <p className="mt-5 text-lead">Para criar a conta, bastam e-mail e senha.</p>
            </div>
            <Link href="/criar-conta" className={buttonVariants({ variant: "ipe", size: "lg" })}>
              Criar conta
            </Link>
          </div>
          <div className="mt-20 grid gap-8 border-t border-folha/25 pt-8 lg:grid-cols-[minmax(0,4fr)_minmax(0,8fr)]">
            <Marca />
            <div className="space-y-5">
              <p className="max-w-[65ch]">
                Projeto independente, sem vínculo com a Embrapa. As respostas são geradas por inteligência artificial e não
                substituem a orientação de um agrônomo.
              </p>
              <details data-credits>
                <summary className="w-fit cursor-pointer font-semibold">Créditos das imagens</summary>
                <ul className="mt-3 space-y-1.5 text-sm">
                  {CREDITOS.map(([texto, url]) => (
                    <li key={url}>
                      <a href={url} target="_blank" rel="noreferrer" className="underline-offset-2 hover:underline">{texto}</a>
                    </li>
                  ))}
                  <li>As imagens foram recortadas e redimensionadas.</li>
                </ul>
              </details>
            </div>
          </div>
        </div>
      </footer>
    </>
  );
}
