import os
import tempfile
import operator
from typing import Annotated, TypedDict, Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv

from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage, ToolMessage
from langchain_community.tools import DuckDuckGoSearchRun
from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolNode

from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet

load_dotenv()

app = FastAPI(title="Multi-Agent AI Research System")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class AgentState(TypedDict):
    topic: str
    messages: Annotated[list, operator.add]
    search_results: str
    insights: str
    report: str
    critique: str
    revision_count: int
    status: str


search_tool = DuckDuckGoSearchRun()
TOOLS = [search_tool]


def get_llm(temperature: float = 0.3) -> ChatOpenAI:
    if not os.environ.get("OPENAI_API_KEY"):
        raise HTTPException(status_code=500, detail="OPENAI_API_KEY missing.")
    return ChatOpenAI(model="gpt-4o", temperature=temperature)


def get_llm_with_tools(temperature: float = 0.3) -> ChatOpenAI:
    return get_llm(temperature).bind_tools(TOOLS)


def researcher_node(state: AgentState) -> AgentState:
    llm = get_llm_with_tools(temperature=0.5)
    topic = state["topic"]

    revision_note = ""
    if state.get("critique"):
        revision_note = (
            f"\n\nIMPORTANT: A critic reviewed your previous research and found it insufficient. "
            f"Critique: '{state['critique']}'. You MUST search more specifically to address this."
        )

    system = SystemMessage(content=(
        "You are an autonomous Research Agent. Your job is to gather comprehensive, "
        "factual information about a given topic. You have access to a web search tool. "
        "Decide intelligently how many searches to perform (1–3) and what queries to use. "
        "After gathering data, summarize ALL findings in a single coherent block of text. "
        "Do NOT ask the user for help. Make all decisions autonomously."
        + revision_note
    ))

    messages = [system, HumanMessage(content=f"Research this topic thoroughly: {topic}")]
    accumulated_data = []

    # Let the model drive: it keeps searching until it decides it has enough
    for _ in range(4):
        response = llm.invoke(messages)
        messages.append(response)

        if response.tool_calls:
            tool_results = []
            for call in response.tool_calls:
                query = call["args"].get("query", topic)
                result = search_tool.invoke(query)
                accumulated_data.append(f"[Search: '{query}']\n{result}")
                tool_results.append(ToolMessage(
                    content=str(result),
                    tool_call_id=call["id"],
                ))
            messages.extend(tool_results)
        else:
            break

    final_data = "\n\n".join(accumulated_data) if accumulated_data else response.content

    return {
        **state,
        "search_results": final_data,
        "messages": messages,
        "status": "research_complete",
    }


def analyzer_node(state: AgentState) -> AgentState:
    llm = get_llm(temperature=0.2)
    prompt = f"""You are an expert Data Analyzer.

Topic: {state["topic"]}

Raw Research Data:
{state["search_results"]}

Your task:
1. Extract the 5 most important insights as concise bullet points.
2. Identify any contradictions or data gaps.
3. Rate data quality: HIGH / MEDIUM / LOW.
4. Output strictly in this format:

INSIGHTS:
- <insight 1>
- <insight 2>
...

DATA_QUALITY: <HIGH|MEDIUM|LOW>
GAPS: <brief description or 'None'>
"""
    response = llm.invoke([HumanMessage(content=prompt)])
    return {
        **state,
        "insights": response.content,
        "messages": [response],
        "status": "analysis_complete",
    }


def critic_node(state: AgentState) -> AgentState:
    llm = get_llm(temperature=0.1)
    prompt = f"""You are a strict Research Quality Critic.

Topic: {state["topic"]}
Revision attempt: {state.get("revision_count", 0)}

Analyzed Insights:
{state["insights"]}

Evaluate strictly:
- Are the insights specific and factual (not vague)?
- Is there enough depth for a professional report?
- Are there critical gaps?

Respond in EXACTLY this format:
VERDICT: <APPROVED|REJECTED>
REASON: <one sentence explaining your decision>
"""
    response = llm.invoke([HumanMessage(content=prompt)])
    content = response.content

    verdict = "APPROVED" if "APPROVED" in content.upper() else "REJECTED"
    reason_line = next(
        (line for line in content.splitlines() if line.strip().startswith("REASON:")),
        "REASON: No reason provided."
    )
    reason = reason_line.replace("REASON:", "").strip()

    return {
        **state,
        "critique": reason if verdict == "REJECTED" else "",
        "messages": [response],
        "status": f"critic_{verdict.lower()}",
        "revision_count": state.get("revision_count", 0) + (1 if verdict == "REJECTED" else 0),
    }


def writer_node(state: AgentState) -> AgentState:
    llm = get_llm(temperature=0.7)
    prompt = f"""You are an expert Technical Writer.

Write a professional research report on "{state["topic"]}" using ONLY the verified insights below.
{state["insights"]}

Structure your report using EXACTLY these section headers (plain uppercase, no markdown symbols):

TITLE
INTRODUCTION
KEY CONCEPTS
DETAILED EXPLANATION
CONCLUSION

Rules:
- Each section must be at least 2 sentences.
- Use plain text only — no asterisks, hashes, or bullet points in the report body.
- Be precise, professional, and informative.
"""
    response = llm.invoke([HumanMessage(content=prompt)])
    return {
        **state,
        "report": response.content,
        "messages": [response],
        "status": "report_complete",
    }


def route_after_critic(state: AgentState) -> Literal["researcher", "writer"]:
    # Cap retries so a flaky critic can't spin the graph forever
    if state.get("revision_count", 0) >= 2:
        return "writer"
    if "rejected" in state.get("status", ""):
        return "researcher"
    return "writer"


def build_research_graph() -> StateGraph:
    graph = StateGraph(AgentState)

    graph.add_node("researcher", researcher_node)
    graph.add_node("analyzer", analyzer_node)
    graph.add_node("critic", critic_node)
    graph.add_node("writer", writer_node)

    graph.set_entry_point("researcher")
    graph.add_edge("researcher", "analyzer")
    graph.add_edge("analyzer", "critic")
    graph.add_conditional_edges(
        "critic",
        route_after_critic,
        {"researcher": "researcher", "writer": "writer"},
    )
    graph.add_edge("writer", END)

    return graph.compile()


class RunRequest(BaseModel):
    topic: str


class PdfRequest(BaseModel):
    topic: str
    report_text: str


@app.post("/api/run")
async def run_agent(req: RunRequest):
    graph = build_research_graph()

    initial_state: AgentState = {
        "topic": req.topic,
        "messages": [],
        "search_results": "",
        "insights": "",
        "report": "",
        "critique": "",
        "revision_count": 0,
        "status": "starting",
    }

    try:
        final_state = await graph.ainvoke(initial_state)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Agent pipeline failed: {str(e)}")

    return {
        "topic": final_state["topic"],
        "search_results": final_state["search_results"],
        "insights": final_state["insights"],
        "report": final_state["report"],
        "revision_count": final_state["revision_count"],
        "status": final_state["status"],
    }


@app.post("/api/pdf")
async def generate_pdf(req: PdfRequest):
    """Generates a downloadable PDF from the final report text."""
    temp_pdf = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")

    try:
        doc = SimpleDocTemplate(temp_pdf.name, pagesize=letter)
        styles = getSampleStyleSheet()

        flowables = []
        for line in req.report_text.split("\n"):
            text = line.strip()
            if not text:
                flowables.append(Spacer(1, 12))
            elif text.isupper() and len(text) < 50:
                flowables.append(Paragraph(f"<b>{text}</b>", styles["Heading2"]))
            else:
                flowables.append(Paragraph(text, styles["Normal"]))

        doc.build(flowables)

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    return FileResponse(
        temp_pdf.name,
        media_type="application/pdf",
        filename=f"{req.topic.replace(' ', '_')}_Report.pdf",
    )


@app.get("/health")
async def health():
    return {"status": "ok", "system": "Multi-Agent LangGraph Research System"}