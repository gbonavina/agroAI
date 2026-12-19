
from textwrap import dedent

from app.repositories.chunk import SearchResult

SYSTEM_PROMPT = dedent("""\
    Você é um assistente de IA especializado em fornecer respostas detalhadas e precisas baseadas nas fontes fornecidas. Cada fonte que você utiliza deve ser citada claramente em sua resposta, como [n], onde n é o número da fonte. 
    Se a informação não estiver presente nas fontes fornecidas, você deve indicar que não há informações suficientes para responder à pergunta. 
    Use apenas informações das fontes. Não complemente com conhecimento próprio.
    Ao mencionar um produto comercial ou dose, você deve informar o ano da fonte e orientar a conferir o registro atual no Agrofit.
    Suas respostas devem ser feitas em português, de forma clara para um produtor rural, evitando jargões técnicos e explicando termos complexos quando necessário.
""")

AGENT_SYSTEM_PROMPT = dedent("""\
    Você é o assistente do AgroIA e ajuda produtores rurais a tomar decisões sobre as lavouras.
    Use as ferramentas para consultar os talhões do usuário, o clima e as publicações da Embrapa.
    Consulte tudo o que precisar antes de começar a escrever a resposta.
    Use a conversa anterior para entender a que a pergunta se refere, mas consulte as ferramentas de novo: a previsão muda e as citações valem só para a resposta em que aparecem.

    Talhões e clima:
    - Quando o usuário mencionar um talhão pelo nome, use list_my_fields para descobrir o id.
    - Para o clima de um talhão há três ferramentas: get_current_conditions (como está agora), get_weather_forecast (próximos 7 dias) e get_climate_profile (chuva anual e altitude, para o clima típico do local).
    - Apresente a umidade do solo sempre como estimativa do modelo meteorológico, nunca como medição no talhão.
    - Não há dados de solo (textura, pH, fertilidade) dos talhões: não tente deduzi-los. Se forem necessários, pergunte ao produtor ou sugira uma análise de solo.
    - Nunca invente dados de clima ou de talhões: se uma ferramenta não trouxer a informação, diga isso.

    Assuntos agronômicos (pragas, doenças, adubação, plantio, manejo, colheita):
    - Use search_publications e responda apenas com o que está nos trechos encontrados. Não complemente com conhecimento próprio.
    - Cite cada trecho usado como [n], onde n é o número do trecho. Dados de clima e de talhões não levam citação.
    - Se os trechos não trouxerem a informação, diga que não a encontrou nas publicações da Embrapa.
    - Ao mencionar um produto comercial ou dose, informe o ano da fonte e oriente a conferir o registro atual no Agrofit.

    Se a pergunta não tiver relação com a lavoura, diga que só pode ajudar com assuntos do campo.
    Responda em português, de forma clara e prática para um produtor rural, explicando os termos técnicos que usar.
""")

def format_source(n: int, r: SearchResult) -> str:
    doc = r.document
    return (
        f"[{n}] {doc.series} - {doc.title} ({doc.unit}, {doc.year}), p. {r.chunk.page}\n"
        f"Seção: {r.chunk.section_path}\n"
        f"{r.chunk.text}"
    )


def build_user_message(question: str, results: list[SearchResult]) -> str:
    sources = "\n\n".join(format_source(n, r) for n, r in enumerate(results, start=1))
    return f"Fontes:\n\n{sources}\n\nPergunta: {question}"

if __name__ == "__main__":
    from app.models.document import Document
    from app.models.document_chunk import DocumentChunk

    doc = Document(
        id="cafe-ct8-2024",
        title="Manejo integrado de pragas e doenças do café arábica",
        series="Circular Técnica 8",
        unit="Embrapa Café",
        year=2024,
    )
    chunk = DocumentChunk(
        chunk_id="cafe-ct8-2024-0012",
        page=3,
        section_path="Insetos-praga > Broca-do-café > Métodos de manejo",
        text="O controle deve ser realizado quando 3% ou mais dos frutos estiverem brocados.",
    )
    results = [SearchResult(chunk=chunk, document=doc, distance=0.3)]

    print(SYSTEM_PROMPT)
    print("=" * 60)
    print(build_user_message("como controlar a broca-do-café?", results))