import asyncio

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.ai.agent.graph import build_agent
from app.ai.agent.tools import make_tools
from app.ai.prompts import AGENT_SYSTEM_PROMPT
from app.core.config import settings
from app.models.user import User

EMAIL = "user@example.com"
PERGUNTA = "Vai chover no talhão 1 essa semana? Dá pra pulverizar quando?"  # use o nome de um talhão seu


async def main() -> None:
    engine = create_async_engine(settings.database_url)
    Session = async_sessionmaker(engine)

    async with Session() as session:
        user = (await session.execute(select(User).where(User.email == EMAIL))).scalar_one()
        agent = build_agent(make_tools(user, session))

        inputs = {"messages": [("system", AGENT_SYSTEM_PROMPT), ("user", PERGUNTA)]}
        async for update in agent.astream(inputs, config={"recursion_limit": 10}, stream_mode="updates"):
            for node, data in update.items():
                msg = data["messages"][-1]
                print(f"\n--- nó: {node} ---")
                if getattr(msg, "tool_calls", None):
                    for call in msg.tool_calls:
                        print(f"pede ferramenta: {call['name']}({call['args']})")
                else:
                    print(msg.content)

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())