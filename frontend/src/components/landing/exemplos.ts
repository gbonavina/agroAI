import type { Cultura, Fonte } from "@/lib/tipos";

const INFOTECA = "https://www.infoteca.cnptia.embrapa.br/infoteca/bitstream/doc";

const ARABICA = {
  document_title: "Manejo integrado de pragas e doenças do café arábica",
  series: "Circular Técnica 8",
  year: 2024,
  section_path: "",
  pdf_url: `${INFOTECA}/1167902/1/Circular-Tecnica-8-Manejo-integrado-de-pragas.pdf`,
};
const CARTUCHO = {
  document_title: "Manejo de lagarta-do-cartucho em sistemas de produção integrados com braquiária",
  series: "Comunicado Técnico 260",
  year: 2023,
  section_path: "",
  pdf_url: `${INFOTECA}/1159228/1/Manejo-de-lagarta-do-cartucho-em-sistemas-de-producao-integrados.pdf`,
};
const GREENING = {
  document_title: "Tecnologias para Prevenção e Manejo do Huanglongbing (HLB) em Polos de Citricultura de Base Familiar",
  series: "Documentos 471",
  year: 2018,
  section_path: "",
  pdf_url: `${INFOTECA}/1101890/1/DOCUMENTO471.pdf`,
};

export type Exemplo = { cultura: Cultura; pergunta: string; resposta: string; fontes: Fonte[] };

// As respostas resumem os trechos, que são literais do acervo (data/chunks).
export const EXEMPLOS: Exemplo[] = [
  {
    cultura: "cafe",
    pergunta: "Quando devo controlar a broca-do-café?",
    resposta: `Comece o controle quando **3% ou mais dos frutos** estiverem brocados, ou seja, furados pela broca. [1]

Para chegar nesse número, ande em zigue-zague e conte os frutos de 30 plantas por talhão de cerca de 1 ha. Em cada planta, olhe um ramo de cima, um do meio e um de baixo. [1]

Se usar armadilhas, o sinal é outro: **100 brocas por armadilha**. [2]

No conilon e no robusta, o limite também é de 3%, com contagem em 20 plantas por talhão. [3]`,
    fontes: [
      {
        ...ARABICA,
        chunk_id: "cafe-ct8-2024-0009",
        page: 3,
        text: "Pode-se realizar esse monitoramento através da contagem de frutos brocados em 30 plantas por talhão (de aproximadamente 1 ha), escolhidas aleatoriamente andando em \"zigue-zague\" na lavoura. Em cada planta, deve-se escolher um ramo da parte superior da planta, um do meio e um da parte mais baixa. […] **O controle deve ser realizado quando 3% ou mais dos frutos estiverem brocados.**",
      },
      {
        ...ARABICA,
        chunk_id: "cafe-ct8-2024-0010",
        page: 3,
        text: "Deve-se utilizar uma armadilha por hectare, pendurada de 1 m a 1,5 m do solo. A cada 15 dias deve-se trocar a mistura para atrair a broca e **o controle deve ser feito quando atingir 100 brocas por armadilha.**",
      },
      {
        chunk_id: "cafe-ct9-2024-0006",
        document_title: "Manejo integrado de pragas e doenças dos cafés conilon e robusta",
        series: "Circular Técnica 9",
        year: 2024,
        page: 3,
        section_path: "",
        text: "A contagem de frutos brocados deve ocorrer em 20 plantas por talhão, escolhidas aleatoriamente andando em zigue-zague no talhão. […] **O controle deve ser realizado quando 3% dos frutos estiverem brocados.**",
        pdf_url: `${INFOTECA}/1170688/1/Embrapa-Cafe-Circular-Tecnica-9.pdf`,
      },
    ],
  },
  {
    cultura: "milho",
    pergunta: "Qual a hora de entrar contra a lagarta-do-cartucho?",
    resposta: `Entre com o controle químico quando cerca de **20% das plantas** estiverem raspadas ou com as folhas começando a furar. [1]

Não espere a lagarta crescer: as medidas dificilmente funcionam nas que passam de **1,5 cm**. [2]

Se for soltar a vespinha *Trichogramma*, que ataca os ovos, o momento é quando houver de **três a quatro mariposas** nas armadilhas de feromônio. [3]`,
    fontes: [
      {
        ...CARTUCHO,
        chunk_id: "milho-cot260-2023-0004",
        page: 4,
        text: "De maneira geral, o controle químico com uso de inseticidas para manejo das lagartas é recomendado **quando a infestação da praga atingir um nível de controle (NC) em torno de 20% das plantas raspadas e/ou com início de folhas furadas**, isto é, nota acima de 3 na escala de injúrias (Picanço et al., 2010).",
      },
      {
        ...CARTUCHO,
        chunk_id: "milho-cot260-2023-0001",
        page: 2,
        text: "No entanto, as medidas de controle estão sempre focadas nas lagartas menores e **dificilmente são eficientes para as lagartas acima de 1,5 cm**. Assim, manter o monitoramento constante é uma estratégia fundamental para a tomada de decisão, desde os estádios de desenvolvimento iniciais das plantas.",
      },
      {
        ...CARTUCHO,
        chunk_id: "milho-cot260-2023-0005",
        page: 4,
        text: "**Quando nas armadilhas houver de três a quatro mariposas adultas, esse será o momento indicado para a liberação dos parasitoides.** Esses agentes de controle biológico atuarão exclusivamente sobre os ovos da praga, por isso é necessário focar as liberações na fase de ovos de S. frugiperda.",
      },
    ],
  },
  {
    cultura: "laranja",
    pergunta: "De quanto em quanto tempo inspeciono o pomar contra o greening?",
    resposta: `Pelo menos **a cada três meses**, olhando todas as plantas. Não vale fazer por amostragem. [1]

Dê preferência ao período de **fevereiro a setembro**, quando os sintomas aparecem mais. [1]

Achou planta doente? Ela deve ser eliminada, não importa a idade nem a gravidade dos sintomas. [2]

Se mais de **28% das plantas** do talhão tiverem sintomas, a recomendação é erradicar o talhão inteiro. [3]`,
    fontes: [
      {
        ...GREENING,
        chunk_id: "laranja-doc471-2018-0016",
        page: 15,
        text: "As inspeções das plantas quanto ao HLB devem ser realizadas durante todo o ano, por meio de vistorias de ramos com brotações, **preferencialmente no período de fevereiro a setembro**, quando os sintomas da doença são mais visíveis. Todas as plantas do pomar devem ser inspecionadas, não cabendo análises por amostragem. Segundo o Fundecitrus (2018), **as inspeções devem ser feitas pelo menos a cada três meses.**",
      },
      {
        ...GREENING,
        chunk_id: "laranja-doc471-2018-0017",
        page: 17,
        text: "Importante acrescentar que **todas as plantas infectadas com HLB devem ser eliminadas, independentemente da idade e da severidade dos sintomas.**",
      },
      {
        ...GREENING,
        chunk_id: "laranja-doc471-2018-0019",
        page: 17,
        text: "**Talhões ou pomares com incidência de plantas sintomáticas superiores a 28% devem ser erradicados**, pois, nesse estágio, estima-se que praticamente todas as plantas, inclusive as sem sintomas, estejam contaminadas com o HLB (Fundecitrus, 2018).",
      },
    ],
  },
];
