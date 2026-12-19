import logging

import httpx
from langchain_core.tools import tool
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.prompts import format_source
from app.core.water_balance import SOIL_STORAGE_MM
from app.integrations.open_meteo import get_current_conditions as fetch_current_conditions
from app.integrations.open_meteo import get_daily_forecast
from app.models.enum import Crop
from app.models.user import User
from app.repositories.chunk import SearchResult
from app.repositories.field_repository import FieldRepository
from app.services.climate_service import get_cached_climate_profile
from app.services.rag_service import RagService

logger = logging.getLogger(__name__)


# fora do ar, lenta ou com uma resposta em formato inesperado
WEATHER_ERRORS = (httpx.HTTPError, ValueError, LookupError, TypeError)


MONTHS = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]


def _number(value: float | None, unit: str, decimals: int = 0) -> str:
    return "sem dado" if value is None else f"{value:.{decimals}f} {unit}"


def make_tools(user: User, session: AsyncSession, redis: Redis):
    fields = FieldRepository(session)

    def not_found(field_id: int) -> str:
        return f"Talhão {field_id} não encontrado entre os talhões do usuário."

    @tool
    async def get_weather_forecast(field_id: int) -> str:
        """Previsão do tempo dos próximos 7 dias na localização de um talhão do usuário: chuva,
        temperaturas mínima e máxima, vento e evapotranspiração de referência (ET0, em mm: o
        quanto o clima do dia puxa de água; o consumo real depende da cultura e da fase). Use quando a pergunta envolver os próximos dias: chuva,
        geada, irrigação ou o melhor dia para plantar, colher ou pulverizar."""
        location = await fields.get_location(field_id, owner_id=user.id)
        if location is None:
            return not_found(field_id)

        try:
            days = await get_daily_forecast(location.lat, location.lon)
        except WEATHER_ERRORS as error:
            logger.warning("Falha ao buscar a previsão", exc_info=error)
            return "O serviço de previsão do tempo está indisponível no momento."

        lines = [f'Previsão para o talhão "{location.name}":']
        for d in days:
            lines.append(
                f"{d.day.isoformat()}: chuva {d.rain_mm:.1f} mm (prob. {d.rain_probability}%), "
                f"{d.temp_min:.0f}–{d.temp_max:.0f} °C, vento até {d.wind_max_kmh:.0f} km/h, "
                f"ET0 {_number(d.et0_mm, 'mm', 1)}"
            )
        return "\n".join(lines)

    @tool
    async def get_current_conditions(field_id: int) -> str:
        """Condições de agora na localização de um talhão do usuário: temperatura, umidade do ar,
        vento, chuva, umidade e temperatura do solo na superfície e altitude. Use para perguntas
        sobre este momento, como "dá pra pulverizar agora?" ou "o solo está úmido?". Para os
        próximos dias, use get_weather_forecast."""
        location = await fields.get_location(field_id, owner_id=user.id)
        if location is None:
            return not_found(field_id)

        try:
            c = await fetch_current_conditions(location.lat, location.lon)
        except WEATHER_ERRORS as error:
            logger.warning("Falha ao buscar as condições atuais", exc_info=error)
            return "O serviço de condições atuais do tempo está indisponível no momento."

        return (
            f'Condições no talhão "{location.name}" em {c.time:%d/%m/%Y às %H:%M} '
            "(horário de Brasília):\n"
            f"Ar: {_number(c.temp, '°C')}, umidade relativa {_number(c.humidity, '%')}, "
            f"vento {_number(c.wind_kmh, 'km/h')}, "
            f"chuva nos últimos 15 min {_number(c.rain_mm, 'mm', 1)}\n"
            "Umidade do solo (ESTIMATIVA do modelo meteorológico, não é medição no talhão): "
            f"0–1 cm {_number(c.soil_moisture_0_1cm, 'm³/m³', 2)}, "
            f"1–3 cm {_number(c.soil_moisture_1_3cm, 'm³/m³', 2)}, "
            f"3–9 cm {_number(c.soil_moisture_3_9cm, 'm³/m³', 2)}\n"
            "Temperatura do solo (também estimada): "
            f"superfície {_number(c.soil_temp_0cm, '°C')}, 6 cm {_number(c.soil_temp_6cm, '°C')}\n"
            f"Altitude: {_number(c.elevation_m, 'm')}"
        )

    @tool
    async def get_climate_profile(field_id: int) -> str:
        """Perfil climático da localização de um talhão do usuário: temperatura média
        anual, chuva por ano e por mês, evapotranspiração de referência (ET0) por mês, déficit
        hídrico pelo método de Thornthwaite-Mather e altitude, dos últimos 5 anos completos. Use para
        perguntas sobre o clima típico da região, quanto chove, meses secos, déficit hídrico ou
        aptidão da área para uma cultura.
        Não serve para o tempo de agora nem para a previsão."""
        location = await fields.get_location(field_id, owner_id=user.id)
        if location is None:
            return not_found(field_id)

        try:
            profile = await get_cached_climate_profile(redis, location.lat, location.lon)
        except WEATHER_ERRORS as error:
            logger.warning("Falha ao buscar o perfil climático", exc_info=error)
            return "O serviço de dados climáticos históricos está indisponível no momento."

        years = ", ".join(
            f"{year}: {_number(rain, 'mm')}" for year, rain in profile.annual_rain_mm.items()
        )
        deficit = profile.monthly_deficit_mm
        et0 = profile.monthly_et0_mm
        months = "\n".join(
            f"{month}: chuva {profile.monthly_rain_mm[i]:.0f}, "
            f"ET0 {f'{et0[i]:.0f}' if et0 else 'sem dado'}, "
            f"déficit {f'{deficit[i]:.0f}' if deficit else 'sem dado'}"
            for i, month in enumerate(MONTHS)
        )
        return (
            f'Perfil climático do talhão "{location.name}" (estimativa de modelo, não é medição '
            "de pluviômetro):\n"
            f"Chuva por ano: {years}\n"
            f"Média anual: {_number(profile.mean_annual_rain_mm, 'mm')}\n"
            f"Temperatura média anual: {_number(profile.mean_temp, '°C', 1)}\n"
            f"Médias por mês, em mm:\n{months}\n"
            "Déficit hídrico anual (balanço de Thornthwaite-Mather, supondo que o solo armazena "
            f"{SOIL_STORAGE_MM:.0f} mm de água; parte da temperatura, por isso não é a ET0 menos "
            "a chuva): "
            f"{_number(sum(deficit) if deficit else None, 'mm')}\n"
            f"Altitude: {_number(profile.elevation_m, 'm')}"
        )

    @tool
    async def list_my_fields() -> str:
        """Lista os talhões do usuário com id, nome, fazenda, município e estado (UF), área e cultura
        da safra em andamento. Use para descobrir o id de um talhão a partir do nome que o usuário
        mencionou, ou em que região ele fica."""
        items = await fields.list_for_owner(user.id)
        if not items:
            return "O usuário ainda não cadastrou nenhum talhão."
        return "\n".join(
            f"id={f.id} | {f.name} ({f.farm_name}, {f.municipality}/{f.state}) | {f.area_ha:.1f} ha | "
            f"safra atual: {f.crop.value if f.crop else 'nenhuma'}"
            for f in items
        )

    return [list_my_fields, get_weather_forecast, get_current_conditions, get_climate_profile]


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
