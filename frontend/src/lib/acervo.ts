import type { Cultura } from "./tipos";

// Cópia do catálogo carregado no banco (data/fontes_embrapa.json, fora do git).
// Ao incluir uma publicação no acervo, atualize aqui também.
export type Publicacao = { titulo: string; serie: string; ano: number; unidade: string; url: string };

export const ACERVO: Record<Cultura, Publicacao[]> = {
  soja: [
    {
      titulo: "Secagem de grãos de soja: recomendações para preservação da qualidade",
      serie: "Circular Técnica 224",
      ano: 2026,
      unidade: "Embrapa Soja",
      url: "https://www.infoteca.cnptia.embrapa.br/infoteca/handle/doc/1187795",
    },
    {
      titulo: "Principais nematoides em áreas produtoras de soja no Brasil",
      serie: "Circular Técnica 202",
      ano: 2024,
      unidade: "Embrapa Soja",
      url: "https://www.infoteca.cnptia.embrapa.br/infoteca/handle/doc/1164703",
    },
    {
      titulo: "Tecnologias de manejo da fertilidade do solo e avaliação do estado nutricional da soja",
      serie: "Documentos 458",
      ano: 2023,
      unidade: "Embrapa Soja",
      url: "https://www.infoteca.cnptia.embrapa.br/infoteca/handle/doc/1160226",
    },
    {
      titulo: "Eficiência de fungicidas para controle de doenças de final de ciclo da soja na safra 2022/2023: resultados sumarizados dos ensaios cooperativos",
      serie: "Circular Técnica 193",
      ano: 2023,
      unidade: "Embrapa Soja",
      url: "https://www.infoteca.cnptia.embrapa.br/infoteca/handle/doc/1154333",
    },
    {
      titulo: "Tecnologias de produção de soja",
      serie: "Sistemas de Produção 17",
      ano: 2020,
      unidade: "Embrapa Soja",
      url: "https://www.infoteca.cnptia.embrapa.br/infoteca/handle/doc/1123928",
    },
  ],
  milho: [
    {
      titulo: "Manejo de lagarta-do-cartucho em sistemas de produção integrados com braquiária",
      serie: "Comunicado Técnico 260",
      ano: 2023,
      unidade: "Embrapa Milho e Sorgo",
      url: "https://www.infoteca.cnptia.embrapa.br/infoteca/handle/doc/1159228",
    },
    {
      titulo: "Cigarrinha-do-milho: desafios ao manejo de enfezamentos e viroses na cultura do milho",
      serie: "Documentos 149",
      ano: 2022,
      unidade: "Embrapa Agropecuária Oeste",
      url: "https://www.infoteca.cnptia.embrapa.br/infoteca/handle/doc/1152076",
    },
    {
      titulo: "Monitoramento do uso de fungicidas na cultura do milho no Brasil",
      serie: "Circular Técnica 249",
      ano: 2018,
      unidade: "Embrapa Milho e Sorgo",
      url: "https://www.infoteca.cnptia.embrapa.br/infoteca/handle/doc/1100641",
    },
    {
      titulo: "Cultivo do milho (9ª edição)",
      serie: "Sistema de Produção 1",
      ano: 2015,
      unidade: "Embrapa Milho e Sorgo",
      url: "https://www.infoteca.cnptia.embrapa.br/infoteca/handle/doc/486917",
    },
    {
      titulo: "Fertilidade do solo e manejo da adubação NPK para alta produtividade de milho no Brasil Central",
      serie: "Circular Técnica 181",
      ano: 2012,
      unidade: "Embrapa Milho e Sorgo",
      url: "https://www.infoteca.cnptia.embrapa.br/infoteca/handle/doc/951901",
    },
  ],
  cafe: [
    {
      titulo: "Recomendações técnicas para o manejo sustentável da produção de café no Sul de Minas",
      serie: "Comunicado Técnico 8",
      ano: 2026,
      unidade: "Embrapa Café",
      url: "https://www.infoteca.cnptia.embrapa.br/infoteca/handle/doc/1186186",
    },
    {
      titulo: "Manejo integrado de pragas e doenças do café arábica",
      serie: "Circular Técnica 8",
      ano: 2024,
      unidade: "Embrapa Café",
      url: "https://www.infoteca.cnptia.embrapa.br/infoteca/handle/doc/1167902",
    },
    {
      titulo: "Manejo integrado de pragas e doenças dos cafés conilon e robusta",
      serie: "Circular Técnica 9",
      ano: 2024,
      unidade: "Embrapa Café",
      url: "https://www.infoteca.cnptia.embrapa.br/infoteca/handle/doc/1170688",
    },
    {
      titulo: "Boas práticas agrícolas aplicadas à lavoura cafeeira para o estado de Minas Gerais",
      serie: "Sistemas de Produção 1",
      ano: 2022,
      unidade: "Embrapa Café",
      url: "https://www.infoteca.cnptia.embrapa.br/infoteca/handle/doc/1148365",
    },
    {
      titulo: "Recomendações técnicas para o cultivo irrigado do café canéfora no Cerrado",
      serie: "Circular Técnica 48",
      ano: 2021,
      unidade: "Embrapa Cerrados",
      url: "https://www.infoteca.cnptia.embrapa.br/handle/doc/1135273",
    },
  ],
  cana: [
    {
      titulo: "Atualizações das recomendações de adubação fosfatada para a cana-de-açúcar no Cerrado",
      serie: "Circular Técnica 54",
      ano: 2022,
      unidade: "Embrapa Cerrados",
      url: "https://www.infoteca.cnptia.embrapa.br/infoteca/handle/doc/1148000",
    },
    {
      titulo: "Áreas preferenciais para recolhimento do palhiço da cana-de-açúcar visando à redução de doenças",
      serie: "Comunicado Técnico 264",
      ano: 2021,
      unidade: "Embrapa Agropecuária Oeste",
      url: "https://www.infoteca.cnptia.embrapa.br/infoteca/handle/doc/1136021",
    },
    {
      titulo: "Recomendações para o uso de composto orgânico adicionado de vinhaça em cultivo de cana-de-açúcar",
      serie: "Comunicado Técnico 229",
      ano: 2019,
      unidade: "Embrapa Tabuleiros Costeiros",
      url: "https://www.infoteca.cnptia.embrapa.br/infoteca/handle/doc/1124499",
    },
    {
      titulo: "Sistema de produção de cana-de-açúcar para o Rio Grande do Sul",
      serie: "Sistemas de Produção 23",
      ano: 2016,
      unidade: "Embrapa Clima Temperado",
      url: "https://www.infoteca.cnptia.embrapa.br/infoteca/handle/doc/1076589",
    },
    {
      titulo: "Recomendações para obter um controle biológico mais eficaz da broca-da-cana-de-açúcar",
      serie: "Comunicado Técnico 181",
      ano: 2012,
      unidade: "Embrapa Agropecuária Oeste",
      url: "https://www.infoteca.cnptia.embrapa.br/infoteca/handle/doc/941886",
    },
  ],
  laranja: [
    {
      titulo: "Mosca-negra-dos-citros Aleurocanthus woglumi (Hemiptera: Aleyrodidae): ocorrência, hospedeiros, danos, disseminação, monitoramento e controle",
      serie: "Documentos 247",
      ano: 2021,
      unidade: "Embrapa Mandioca e Fruticultura",
      url: "https://www.infoteca.cnptia.embrapa.br/infoteca/handle/doc/1135216",
    },
    {
      titulo: "Calagem e adubação para os citros (laranjeiras, limeiras-ácidas e tangerineiras)",
      serie: "Capítulo 9 do livro Recomendações de calagem e adubação para abacaxi, acerola, banana, citros, mamão, mandioca, manga e maracujá",
      ano: 2021,
      unidade: "Embrapa Mandioca e Fruticultura",
      url: "https://www.infoteca.cnptia.embrapa.br/infoteca/handle/doc/1134672",
    },
    {
      titulo: "Porta-enxertos para diversificação de pomares de laranjeira 'Pera' nos Tabuleiros Costeiros da Bahia e Sergipe",
      serie: "Comunicado Técnico 232",
      ano: 2020,
      unidade: "Embrapa Tabuleiros Costeiros",
      url: "https://www.infoteca.cnptia.embrapa.br/infoteca/handle/doc/1127524",
    },
    {
      titulo: "Tecnologias para Prevenção e Manejo do Huanglongbing (HLB) em Polos de Citricultura de Base Familiar",
      serie: "Documentos 471",
      ano: 2018,
      unidade: "Embrapa Clima Temperado",
      url: "https://www.infoteca.cnptia.embrapa.br/infoteca/handle/doc/1101890",
    },
    {
      titulo: "Minimudas: produção de mudas de citros em recipientes pequenos",
      serie: "Circular Técnica 123",
      ano: 2017,
      unidade: "Embrapa Mandioca e Fruticultura",
      url: "https://www.infoteca.cnptia.embrapa.br/infoteca/handle/doc/1077559",
    },
  ],
};
