import os
from langchain_openai import ChatOpenAI
from langchain.agents import AgentExecutor, create_react_agent
from langchain_community.tools.tavily_search import TavilySearchResults
from langchain.tools import Tool
from langchain.prompts import PromptTemplate
from langchain.callbacks.base import BaseCallbackHandler
from prompts import SYSTEM_PROMPT, PLANNING_PROMPT_TEMPLATE
from typing import AsyncGenerator
import asyncio


# ── Search tool with call counter ──────────────────────────────────────────

class LimitedTavilySearch:
    """Tavily search wrapper that caps at max_calls."""

    def __init__(self, tavily_api_key: str, max_calls: int = 6):
        self.max_calls = max_calls
        self.calls = 0
        self._search = TavilySearchResults(
            max_results=5,
            tavily_api_key=tavily_api_key,
        )

    def search(self, query: str) -> str:
        if self.calls >= self.max_calls:
            return "Search limit reached. Use information already gathered to complete the itinerary."
        self.calls += 1
        print(f"[Search #{self.calls}] {query}")
        try:
            results = self._search.invoke(query)
            # results is a list of dicts: [{url, content}, ...]
            combined = "\n\n".join(r.get("content", "") for r in results)
            return combined[:3000]  # trim to avoid context bloat
        except Exception as e:
            return f"Search failed: {str(e)}. Use general knowledge for this destination."

    def reset(self):
        self.calls = 0


# ── ReAct prompt template ───────────────────────────────────────────────────

REACT_TEMPLATE = """You are an expert travel planner agent. Use web search to gather information and build a detailed itinerary.

{system_prompt}

You have access to the following tools:
{tools}

Use the following format EXACTLY:

Thought: I need to think about what to search for
Action: the action to take, must be one of [{tool_names}]
Action Input: the search query
Observation: the result of the search
... (repeat Thought/Action/Action Input/Observation as needed, max 6 searches)
Thought: I now have enough information to write the complete itinerary
Final Answer: [the complete itinerary following the exact format specified]

Begin!

Task: {input}

{agent_scratchpad}"""


def build_agent(groq_api_key: str, tavily_api_key: str, queue: asyncio.Queue, loop: asyncio.AbstractEventLoop):
    """Build a ReAct agent with Groq + Tavily."""

    # LLM
    llm = ChatOpenAI(
        model="llama-3.3-70b-versatile",
        api_key=groq_api_key,
        base_url="https://api.groq.com/openai/v1",
        temperature=0.7,
        streaming=True,
        callbacks=[StreamingCallbackHandlerSync(queue, loop)],
    )

    # Search tool
    searcher = LimitedTavilySearch(tavily_api_key=tavily_api_key, max_calls=6)
    tools = [
        Tool(
            name="web_search",
            func=searcher.search,
            description=(
                "Search the web for travel information. Input should be a specific search query. "
                "Use for: attractions, hotel prices, food costs, transport info, travel tips."
            ),
        )
    ]

    # Prompt
    prompt = PromptTemplate(
        template=REACT_TEMPLATE,
        input_variables=["input", "agent_scratchpad", "tools", "tool_names"],
        partial_variables={"system_prompt": SYSTEM_PROMPT},
    )

    agent = create_react_agent(llm, tools, prompt)
    executor = AgentExecutor(
        agent=agent,
        tools=tools,
        verbose=True,
        max_iterations=10,
        handle_parsing_errors=True,
        return_intermediate_steps=False,
    )
    return executor, searcher


class StreamingCallbackHandlerSync(BaseCallbackHandler):
    """Thread-safe streaming callback for LangChain → asyncio queue."""

    def __init__(self, queue: asyncio.Queue, loop: asyncio.AbstractEventLoop):
        self.queue = queue
        self.loop = loop

    def _put(self, item):
        self.loop.call_soon_threadsafe(self.queue.put_nowait, item)

    def on_llm_new_token(self, token: str, **kwargs):
        self._put(token)

    def on_agent_action(self, action, **kwargs):
        self._put(f"\n\n🔍 **Searching:** {action.tool_input}\n\n")

    def on_tool_end(self, output, **kwargs):
        self._put("✅ *Got results — planning next steps...*\n\n")

    def on_agent_finish(self, finish, **kwargs):
        self._put(None)  # sentinel → stream done

    def on_chain_error(self, error, **kwargs):
        self._put(f"\n\n❌ Error: {str(error)}")
        self._put(None)


# ── Async generator that runs agent in thread ───────────────────────────────

async def run_agent_streaming(
    destination: str,
    budget: float,
    currency: str,
    days: int,
    style: str,
    groq_api_key: str,
    tavily_api_key: str,
) -> AsyncGenerator[str, None]:

    loop = asyncio.get_event_loop()
    queue: asyncio.Queue = asyncio.Queue()

    executor, searcher = build_agent(groq_api_key, tavily_api_key, queue, loop)
    searcher.reset()

    task_input = PLANNING_PROMPT_TEMPLATE.format(
        days=days,
        destination=destination,
        style=style,
        currency=currency,
        budget=int(budget),
    )

    async def run_in_thread():
        await loop.run_in_executor(
            None,
            lambda: executor.invoke({"input": task_input}),
        )

    asyncio.create_task(run_in_thread())

    while True:
        token = await queue.get()
        if token is None:
            break
        yield token