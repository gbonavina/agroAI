"""Testa a ferramenta de previsão do tempo do agente.

Uso (a partir de backend/):
  uv run python -m scripts.test_weather_tool                  # primeiro usuário com talhão
  uv run python -m scripts.test_weather_tool email@exemplo.com
"""

import asyncio
import sys

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.ai.agent.tools import make_tools
from app.core.config import settings
from app.core.redis import get_redis
from app.integrations.open_meteo import get_daily_forecast
from app.models.farm import Farm
from app.models.field import Field
from app.models.user import User


async def main() -> None:
    # 1. O cliente sozinho, sem banco nem agente (oeste da Bahia)
    print("=== 1. Cliente Open-Meteo ===")
    for d in await get_daily_forecast(-12.15, -45.20):
        print(d)

    engine = create_async_engine(settings.database_url)  # sem echo
    Session = async_sessionmaker(engine)

    async with Session() as session:
        stmt = select(User).join(Farm, Farm.owner_id == User.id).join(Field, Field.farm_id == Farm.id)
        if len(sys.argv) > 1:
            stmt = stmt.where(User.email == sys.argv[1])
        user = (await session.execute(stmt.order_by(User.id).limit(1))).scalar_one_or_none()
        if user is None:
            sys.exit("Nenhum usuário com talhão encontrado: confira o e-mail ou cadastre um talhão.")

        # um talhão do usuário e um de outra pessoa (se existir)
        own_field = (await session.execute(
            select(Field.id).join(Farm).where(Farm.owner_id == user.id).limit(1)
        )).scalar_one()
        other_field = (await session.execute(
            select(Field.id).join(Farm).where(Farm.owner_id != user.id).limit(1)
        )).scalar_one_or_none()

        _, weather_tool, *_ = make_tools(user, session, get_redis())

        # 2. O que o modelo vai ver sobre a ferramenta
        print("\n=== 2. Schema da ferramenta ===")
        print("nome:", weather_tool.name)
        print("descrição:", weather_tool.description)
        print("argumentos:", weather_tool.args)

        # 3. A ferramenta com um talhão do usuário
        print(f"\n=== 3. Talhão do usuário (id={own_field}) ===")
        print(await weather_tool.ainvoke({"field_id": own_field}))

        # 4. A ferramenta com o talhão de outra pessoa: precisa dar "não encontrado"
        print(f"\n=== 4. Talhão de outro usuário (id={other_field}) ===")
        if other_field is None:
            print("(não há talhão de outro usuário no banco; crie um com outra conta para testar)")
        else:
            print(await weather_tool.ainvoke({"field_id": other_field}))

        # 5. Um talhão que não existe
        print("\n=== 5. Talhão inexistente ===")
        print(await weather_tool.ainvoke({"field_id": 999999}))

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
