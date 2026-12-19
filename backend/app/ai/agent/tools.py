import httpx
from langchain_core.tools import tool
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.prompts import format_source
from app.integrations.open_meteo import get_daily_forecast
from app.models.enum import Crop
from app.models.user import User
from app.repositories.chunk import SearchResult
from app.repositories.field_repository import FieldRepository
from app.services.rag_service import RagService


def make_tools(user: User, session: AsyncSession):
    fields = FieldRepository(session)

    @tool
    async def get_weather_forecast(field_id: int) -> str:
        """Previsão do tempo dos próximos 7 dias (chuva, temperaturas mínima e máxima, vento)
        na localização de um talhão do usuário. Use quando a pergunta envolver chuva, clima,
        geada ou o melhor momento para plantar, colher ou pulverizar."""
        location = await fields.get_location(field_id, owner_id=user.id)
        if location is None:
            return f"Talhão {field_id} não encontrado entre os talhões do usuário."

        try:
            days = await get_daily_forecast(location.lat, location.lon)
        except httpx.HTTPError:
            return "O serviço de previsão do tempo está indisponível no momento."

        lines = [f'Previsão para o talhão "{location.name}":']
        for d in days:
            lines.append(
                f"{d.day.isoformat()}: chuva {d.rain_mm:.1f} mm (prob. {d.rain_probability}%), "
                f"{d.temp_min:.0f}–{d.temp_max:.0f} °C, vento até {d.wind_max_kmh:.0f} km/h"
            )
        return "\n".join(lines)

    @tool
    async def list_my_fields() -> str:
        """Lista os talhões do usuário com id, nome, fazenda, área e cultura da safra em andamento.
        Use para descobrir o id de um talhão a partir do nome que o usuário mencionou."""
        items = await fields.list_for_owner(user.id)
        if not items:
            return "O usuário ainda não cadastrou nenhum talhão."
        return "\n".join(
            f"id={f.id} | {f.name} ({f.farm_name}) | {f.area_ha:.1f} ha | "
            f"safra atual: {f.crop.value if f.crop else 'nenhuma'}"
            for f in items
        )

    return [list_my_fields, get_weather_forecast]


def make_search_tool(rag: RagService, k: int, crop: Crop | None, sources: list[SearchResult]):
    """Busca nas publicações. Acumula em `sources` os trechos, na ordem dos números [n]."""

    @tool
    async def search_publications(query: str) -> str:
        """Busca trechos de publicações da Embrapa sobre soja, milho, café, cana e laranja:
        pragas, doenças, adubação, plantio, manejo, colheita. Use em toda pergunta agronômica.
        Escreva em query uma pergunta completa, com a cultura e o problema."""
        results = await rag.relevant_sources(query, k=k, crop=crop)
        if not results:
            return "Nenhum trecho relevante encontrado nas publicações da Embrapa."

        numbers = {s.chunk.chunk_id: n for n, s in enumerate(sources, start=1)}
        blocks = []
        for r in results:
            if r.chunk.chunk_id not in numbers:
                sources.append(r)
                numbers[r.chunk.chunk_id] = len(sources)
            blocks.append(format_source(numbers[r.chunk.chunk_id], r))
        return "\n\n".join(blocks)

    return search_publications
