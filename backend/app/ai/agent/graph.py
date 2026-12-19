from collections.abc import Sequence

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import ToolMessage
from langchain_core.tools import BaseTool
from langchain_openai import ChatOpenAI
from langgraph.graph import START, MessagesState, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from app.core.config import settings

# Depois disso o modelo tem que responder com o que já consultou.
MAX_TOOL_CALLS = 6


def make_llm() -> ChatOpenAI:
    return ChatOpenAI(
        model=settings.llm_model,
        api_key=settings.openai_api_key,
        reasoning_effort=settings.llm_reasoning_effort,
        # /v1/chat/completions não aceita ferramentas junto com reasoning_effort
        use_responses_api=True,
        timeout=60,
    )


def build_agent(tools: Sequence[BaseTool], llm: BaseChatModel | None = None) -> CompiledStateGraph:
    llm = llm or make_llm()
    # uma ferramenta por vez: elas dividem a sessão do banco, que não aceita uso simultâneo
    with_tools = llm.bind_tools(tools, parallel_tool_calls=False)
    must_answer = llm.bind_tools(tools, tool_choice="none")

    async def agent(state: MessagesState):
        used = sum(isinstance(m, ToolMessage) for m in state["messages"])
        model = with_tools if used < MAX_TOOL_CALLS else must_answer
        return {"messages": [await model.ainvoke(state["messages"])]}

    graph = StateGraph(MessagesState)
    graph.add_node("agent", agent)
    graph.add_node("tools", ToolNode(tools))
    graph.add_edge(START, "agent")
    graph.add_conditional_edges("agent", tools_condition)
    graph.add_edge("tools", "agent")
    return graph.compile()
