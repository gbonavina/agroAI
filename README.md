# AgroIA

**Assistente agrícola que responde dúvidas de lavoura citando a publicação da Embrapa e a página, e que leva em conta o clima e os talhões de quem pergunta.**

[**Acessar o site**](https://agroai-nu.vercel.app) · [Resultados](#resultados) · [Arquitetura](#arquitetura) · [Decisões técnicas](#decisões-técnicas) · [Rodar localmente](#rodar-localmente)

![Tela de uma fazenda no AgroIA: talhões desenhados sobre imagem de satélite, previsão de 7 dias e calendário de safras](frontend/public/imagens/tela-fazenda.webp)

## O problema

A Embrapa publica recomendações técnicas gratuitas, mas elas ficam em PDFs que podem passar de 300 páginas. Um chatbot genérico responde rápido, só que sem fonte, e uma dose ou época errada pode custar a safra.

No AgroIA, o produtor desenha os talhões no mapa, registra as safras e pergunta em português. Um agente consulta as publicações, a previsão do tempo e o clima histórico do talhão antes de responder.

> **Quando devo controlar a broca-do-café?**
>
> Comece o controle quando **3% ou mais dos frutos** estiverem brocados, ou seja, furados pela broca. [1]
>
> Se usar armadilhas, o sinal é outro: **100 brocas por armadilha**. [2]
>
> <sub>[1] [2] Embrapa Café, Circular Técnica 8 (2024), p. 3</sub>

<sub>Exemplo da página inicial, resumido a partir de trechos literais do acervo.</sub>

## Resultados

| | |
|---|---|
| **Acervo** | 25 publicações da Embrapa (2012 a 2026), 1.670 páginas, 5 culturas |
| **Base de busca** | 2.733 trechos, 501 deles com tabelas |
| **Respostas corretas** | 74% totalmente corretas e 98% ao menos parcialmente, em 50 perguntas |
| **Recusas** | 10 de 10 perguntas sem resposta no acervo ou fora do tema |
| **Tempo de resposta** | 4,7 s na mediana, até a resposta completa |
| **Testes do backend** | 420 testes passando, 97% de cobertura de linhas |
| **API** | 29 endpoints REST, com streaming das respostas |
| **Produção** | Frontend e API na Vercel, banco no Neon |

### Qualidade das respostas

São 50 perguntas, 10 por cultura, escritas a partir de trechos sorteados do acervo, e outras 10 que o assistente deveria recusar. O assistente completo respondeu a todas, e um segundo modelo comparou cada resposta com o fato esperado e com as fontes.

| Etapa | Métrica | Resultado |
|---|---|---:|
| Busca | Página de origem em 1º lugar | 50% |
| Busca | Página de origem entre os 3 primeiros | 74% |
| Busca | Página de origem entre os 5 primeiros | 78% |
| Resposta | Totalmente correta | 74% (37/50) |
| Resposta | Parcialmente correta | 24% (12/50) |
| Resposta | Incorreta | 2% (1/50) |
| Resposta | Com citação de fonte | 100% (50/50) |
| Resposta | Sem nenhuma afirmação além das fontes | 58% (29/50) |
| Recusa | Fora do tema ou do acervo | 100% (10/10) |

**O ponto a melhorar é a fidelidade às fontes:** em 42% das respostas, o avaliador achou ao menos uma afirmação que os trechos não sustentam, em geral uma generalização. A busca também tem espaço para subir, embora o critério seja rígido: outra página que responda à pergunta conta como erro.

A amostra é pequena, e tanto as perguntas quanto o julgamento foram feitos com apoio de IA. Tudo pode ser conferido caso a caso: [perguntas](evals/perguntas.json), [resultados](evals/resultados.json) e [script](backend/scripts/avaliar_rag.py).

### Visão computacional: doenças em folhas de café

Uma ResNet18 com transfer learning identifica quatro doenças, que podem aparecer juntas na mesma folha. Das 1.744 fotos do dataset BRACOL, 1.221 foram para treino, 261 para validação e 262 para teste. No teste:

| Doença | Precisão | Recall | F1 | AP | Folhas |
|---|---:|---:|---:|---:|---:|
| Ferrugem | 0,93 | 0,85 | **0,89** | 0,97 | 103 |
| Phoma | 0,79 | 0,86 | **0,82** | 0,93 | 119 |
| Bicho-mineiro | 0,83 | 0,76 | **0,79** | 0,86 | 33 |
| Cercosporiose | 0,00 | 0,00 | **0,00** | 0,30 | 19 |

O F1 micro é 0,81 e o F1 macro, 0,63. **O modelo ainda não reconhece cercosporiose**, a classe mais rara, presente em só 129 fotos. Por isso ele ainda não está integrado ao site. Um [experimento em andamento](ml/notebooks/experimento_desbalanceamento.ipynb) compara pesos na loss, amostragem balanceada e colagem de lesões para resolver o desbalanceamento.

## O que ele faz

- **Perguntas com fonte:** as citações da resposta levam ao trecho, à página e ao PDF original.
- **Agente com 5 ferramentas:** busca nas publicações, lista de talhões, condições atuais, previsão de 7 dias e perfil climático de 5 anos.
- **Talhões no mapa:** desenho sobre imagem de satélite, com a área calculada em hectares.
- **Safras:** calendário por talhão, com plantio e previsão de colheita.
- **Conversas:** respostas em tempo real, com histórico e botão de parar.

## Arquitetura

```mermaid
flowchart LR
    U[Navegador] --> N["Next.js 16<br/>sessão em cookies httpOnly"]
    N --> A[FastAPI]
    A --> E{Filtro de escopo}
    E -->|fora do campo| R[Recusa padrão]
    E -->|no escopo| G["Agente LangGraph<br/>até 6 consultas"]
    G --> B[Busca semântica]
    G --> T[Talhões do usuário]
    G --> C[Clima]
    B --> P[("PostgreSQL<br/>pgvector + PostGIS")]
    T --> P
    C --> O[Open-Meteo]
    A --> D[("Redis<br/>cache e limite de uso")]
```

| Camada | Tecnologias |
|---|---|
| Frontend | Next.js 16, React 19, TypeScript, Tailwind CSS 4, Leaflet |
| Backend | Python 3.12, FastAPI, SQLAlchemy 2 assíncrono, Pydantic, Alembic |
| IA | LangGraph, OpenAI (LLM e `text-embedding-3-small`), pgvector com índice HNSW |
| Dados | PostgreSQL 17, PostGIS, Redis |
| Documentos | PyMuPDF4LLM, Docling |
| Visão computacional | PyTorch, torchvision, Albumentations, scikit-learn |

## Decisões técnicas

**Extração híbrida de PDF.** O PyMuPDF4LLM é rápido, mas quebra cabeçalhos de tabela. O Docling acerta bem mais, porém leva cerca de 20 s por página em CPU. O pipeline usa o Docling nas páginas com tabela, e um [script de avaliação](backend/scripts/avaliar_extracao.py) indica quais documentos vale extrair inteiros com ele.

**Trechos que mantêm o contexto.** Um trecho nunca cruza seções e leva o caminho de títulos para o embedding. Tabelas partidas entre páginas [herdam a legenda e o cabeçalho](backend/scripts/create_chunks.py), para que uma linha de dose não fique sem o nome das colunas.

**Filtro de escopo antes do agente.** Uma [classificação separada](backend/app/ai/scope.py) barra perguntas fora do campo e pedidos para mudar as instruções antes que cheguem ao agente.

**Geração independente da conexão.** Se o navegador cair no meio da resposta, a [geração continua](backend/app/services/answer_generation.py) em segundo plano e o texto fica salvo no histórico.

**Déficit hídrico calculado em código.** O [balanço de Thornthwaite-Mather](backend/app/core/water_balance.py) é uma função testada, e a LLM só interpreta o resultado.

**Segurança e custo.** Os tokens ficam em cookies httpOnly, fora do alcance do JavaScript. O refresh token é trocado a cada uso e guardado só como hash, e as senhas usam Argon2. Cada usuário pode fazer 20 perguntas por hora, para conter o gasto com a LLM.

## Rodar localmente

Requisitos: Docker, [uv](https://docs.astral.sh/uv/), Node.js 22+ e uma chave da OpenAI.

**1. Crie o `.env` na raiz:**

```bash
SECRET_KEY=troque-por-um-valor-aleatorio-longo
OPENAI_API_KEY=sua-chave
POSTGRES_USER=agroia
POSTGRES_PASSWORD=agroia
POSTGRES_DB=agroia
DATABASE_URL=postgresql+asyncpg://agroia:agroia@localhost:5432/agroia
```

**2. Suba o banco, o Redis e a API:**

```bash
docker compose up -d db redis
cd backend
uv sync
uv run alembic upgrade head
uv run fastapi dev app/main.py    # documentação em http://localhost:8000/docs
```

**3. Em outro terminal, suba o frontend:**

```bash
cd frontend
npm install
npm run dev                       # http://localhost:3000
```

O acervo e as fotos não são versionados. Sem o acervo, mapa, safras e clima funcionam, mas o assistente não encontra publicações para citar. O pipeline de ingestão está em [`backend/scripts`](backend/scripts).

**Testes** (com o banco e o Redis no ar):

```bash
cd backend && uv run pytest
```

## Estrutura

```
backend/app/        API em camadas: rotas, serviços, repositórios, agente e integrações
backend/scripts/    ingestão: extração dos PDFs, trechos e embeddings
backend/tests/      testes da API, do agente e dos cálculos
frontend/src/       landing e área logada
evals/              perguntas de referência e resultados da avaliação do RAG
ml/                 treino e avaliação do modelo de doenças do café
```

## Processo

Projeto desenvolvido com Scrum. Os códigos `AG-` e `RF` nos commits identificam as tarefas e os requisitos de cada entrega.

## Próximos passos

- [ ] Reduzir as afirmações sem apoio nas fontes e testar busca híbrida com reordenação
- [ ] Melhorar a detecção de cercosporiose e concluir a comparação de tratamentos
- [ ] Integrar o diagnóstico por foto ao assistente
- [ ] Rodar os testes em CI a cada push

## Créditos

Conteúdo técnico das publicações da [Embrapa](https://www.infoteca.cnptia.embrapa.br/), clima do [Open-Meteo](https://open-meteo.com/), imagens de satélite do Esri World Imagery e fotos de folhas do [BRACOL revisado](https://universe.roboflow.com/detection-disease-coffe-leafs/bracol-validado) (CC BY 4.0). Projeto independente, sem vínculo com a Embrapa.

Desenvolvido por [@gbonavina](https://github.com/gbonavina).
