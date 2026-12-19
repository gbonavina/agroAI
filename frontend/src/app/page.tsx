import Link from "next/link";
import { Acervo } from "@/components/landing/acervo";
import { ExemploResposta } from "@/components/landing/exemplo-resposta";
import { PerguntasFrequentes } from "@/components/landing/perguntas-frequentes";
import { PlanteAqui } from "@/components/landing/plante-aqui";
import { SimuladorSafra } from "@/components/landing/simulador-safra";
import { TalhaoVivo } from "@/components/landing/talhao-vivo";
import { Topo } from "@/components/landing/topo";
import { VoltarAoTopo } from "@/components/landing/voltar-ao-topo";
import { Marca } from "@/components/marca";
import { BorderBeam } from "@/components/ui/border-beam";
import { buttonVariants } from "@/components/ui/button";
import { Marquee } from "@/components/ui/marquee";
import { NumberTicker } from "@/components/ui/number-ticker";
import { TextAnimate } from "@/components/ui/text-animate";
import { cn } from "@/lib/utils";

const TITULO = "Sua lavoura no mapa, suas dúvidas com fonte";

const NO_ACERVO = [
  "Como secar a soja sem perder qualidade?",
  "Que porta-enxerto usar na laranja Pera?",
  "Como reduzir o enfezamento do milho?",
  "Quanto fósforo a cana precisa no Cerrado?",
  "Como irrigar o conilon no Cerrado?",
  "Quais nematoides atacam a soja?",
  "Como controlar a broca-da-cana com vespinha?",
  "O que fazer contra a mosca-negra-dos-citros?",
];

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
    r: "Ainda não. O mapa e as safras organizam a sua fazenda. Nas perguntas, você escolhe a cultura, e a busca fica só nas publicações dela.",
  },
  {
    p: "Quem vê os dados da minha fazenda?",
    r: "Só a sua conta. Fazendas, talhões, safras e conversas não aparecem para outros usuários.",
  },
];

const CREDITOS = [
  ["Satélite: Sentinel-2 cloudless 2016, EOX IT Services (contém dados Copernicus Sentinel modificados), CC BY 4.0", "https://s2maps.eu"],
  ["Soja: Marcelo Camargo/Agência Brasil, CC BY 3.0 BR", "https://commons.wikimedia.org/wiki/File:SojaBrasnorte.jpg"],
  ["Milho: Carlos Ebert, CC BY 2.0", "https://commons.wikimedia.org/wiki/File:Corn_field_(16394545545).jpg"],
  ["Café: Bernard Gagnon, CC BY-SA 4.0", "https://commons.wikimedia.org/wiki/File:Coffee_berries_in_Hacienda_Guayabal,_Colombia.jpg"],
  ["Cana: José Reynaldo da Fonseca, CC BY 2.5", "https://commons.wikimedia.org/wiki/File:Faz_S_Sofia_canavial_090607_REFON.JPG"],
  ["Laranja: Zeynel Cebeci, CC BY-SA 3.0", "https://commons.wikimedia.org/wiki/File:Local_Orange_Variety_of_Kozan_-_Kozan_Yerli_Portakal_04.jpg"],
  ["Solo: Carlos Alves, CC BY 3.0", "https://commons.wikimedia.org/wiki/File:Canavial_..._-_panoramio.jpg"],
];

const LARGURA = "mx-auto w-full max-w-7xl px-5 sm:px-8";

function Titulo({ children, className }: { children: string; className?: string }) {
  return (
    <TextAnimate
      as="h2"
      animation="blurInUp"
      by="word"
      once
      duration={0.5}
      className={cn("text-4xl font-bold tracking-tight sm:text-6xl", className)}
    >
      {children}
    </TextAnimate>
  );
}

export default function Landing() {
  return (
    <>
      <Topo />
      <VoltarAoTopo />
      <header className="relative flex flex-col bg-mata-funda text-white lg:min-h-[min(100svh,60rem)]">
        <div
          className={cn(
            LARGURA,
            "pointer-events-none relative z-10 flex flex-1 items-center bg-mata-funda pt-28 pb-10 lg:bg-transparent",
          )}
        >
          <div className="pointer-events-auto max-w-[34rem]">
            <h1 className="text-5xl leading-[1.02] font-bold tracking-tight sm:text-6xl lg:text-7xl">
              {TITULO.split(" ").map((palavra, i) => (
                <span key={i}>
                  <span className="subir inline-block" style={{ animationDelay: `${0.15 + i * 0.09}s` }}>
                    {palavra}
                  </span>{" "}
                </span>
              ))}
            </h1>
            <p className="subir mt-6 max-w-[30rem] text-xl leading-relaxed" style={{ animationDelay: "0.95s" }}>
              Desenhe os talhões sobre a imagem de satélite e registre as safras. Quando surgir uma dúvida, pergunte: a
              resposta mostra a publicação da Embrapa e a página.
            </p>
            <div className="subir mt-8 flex flex-wrap gap-3" style={{ animationDelay: "1.1s" }}>
              <Link href="/criar-conta" className={cn(buttonVariants({ variant: "ipe", size: "lg" }), "relative")}>
                Criar conta
                <BorderBeam size={50} duration={3} borderWidth={3} colorFrom="#fff" colorTo="#0c5a38" />
              </Link>
              <a
                href="#exemplo"
                className={cn(
                  buttonVariants({ variant: "ghost", size: "lg" }),
                  "border-white/50 hover:bg-white/15 hover:text-white",
                )}
              >
                Ver uma resposta
              </a>
            </div>
          </div>
        </div>

        <div className="relative h-[32rem] lg:absolute lg:inset-0 lg:h-auto">
          <TalhaoVivo />
          {/* Só para o texto: escurece a esquerda, longe do talhão */}
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-0 hidden bg-[linear-gradient(90deg,var(--mata-funda)_12%,color-mix(in_srgb,var(--mata-funda)_82%,transparent)_38%,transparent_62%)] lg:block"
          />
        </div>
      </header>

      <main>
        <section aria-label="Exemplos de perguntas que o acervo responde" className="bg-mata text-white">
          <Marquee pauseOnHover className="py-5 [--duration:55s] [--gap:3rem]" repeat={2}>
            {NO_ACERVO.map((p) => (
              <span key={p} className="font-heading text-2xl font-semibold whitespace-nowrap transition-colors hover:text-ipe">
                {p}
              </span>
            ))}
          </Marquee>
        </section>

        <section id="exemplo" className={cn(LARGURA, "py-20 sm:py-28")}>
          <Titulo className="max-w-[20ch]">Confira a resposta na própria publicação</Titulo>
          <p className="mt-5 mb-10 max-w-[60ch] text-xl leading-relaxed text-muted-foreground">
            Escolha uma pergunta. Os números no texto levam ao trecho usado, e de lá você abre o PDF na página certa.
          </p>
          <ExemploResposta />
        </section>

        <section id="acervo" className="bg-brisa">
          <div className={cn(LARGURA, "py-20 sm:py-28")}>
            <h2 className="text-4xl font-bold tracking-tight sm:text-6xl">
              <NumberTicker value={25} startValue={1} /> publicações, cinco culturas
            </h2>
            <p className="mt-5 mb-10 max-w-[60ch] text-xl leading-relaxed">
              A busca acontece só neste acervo, que vai de 2012 a 2026. Se a resposta não estiver nele, o AgroIA avisa que
              não encontrou.
            </p>
            <Acervo />
          </div>
        </section>

        <section id="safras" className={cn(LARGURA, "py-20 sm:py-28")}>
          <Titulo className="max-w-[22ch]">Cada talhão com sua safra, do plantio à colheita</Titulo>
          <p className="mt-5 mb-10 max-w-[60ch] text-xl leading-relaxed text-muted-foreground">
            Informe a cultura, o plantio e a previsão de colheita, e o calendário mostra quanto falta em cada talhão. Arraste
            o controle para passar o tempo nesta fazenda de exemplo.
          </p>
          <SimuladorSafra />
        </section>

        <section className="border-t">
          <div className={cn(LARGURA, "grid gap-10 py-20 sm:py-28 lg:grid-cols-[1fr_2fr]")}>
            <Titulo>Antes de usar</Titulo>
            <PerguntasFrequentes itens={PERGUNTAS} />
          </div>
        </section>

        <PlanteAqui />
      </main>

      <footer className="bg-mata-funda text-white">
        <div className={cn(LARGURA, "grid gap-8 py-12 lg:grid-cols-[1fr_2fr]")}>
          <Marca />
          <div className="space-y-5 text-white/85">
            <p className="max-w-[65ch]">
              Projeto independente, sem vínculo com a Embrapa. As respostas são geradas por inteligência artificial e não
              substituem a orientação de um agrônomo.
            </p>
            <details>
              <summary className="cursor-pointer font-semibold">Créditos das imagens</summary>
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
      </footer>
    </>
  );
}
