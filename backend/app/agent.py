"""
LangGraph agent for the HCP Log Interaction screen.

Role of the agent:
The agent sits behind the chat panel on the right of the screen. A field rep
can type free-form text like "Met Dr. Smith, discussed Product X efficacy,
positive sentiment, shared brochure" and the agent decides which tool(s) to
call to (a) extract structured fields via the LLM, (b) persist/update the
interaction row, (c) pull relevant history for context, and (d) propose
next-step follow-ups. It effectively replaces manual form-filling with a
conversational interface while keeping the structured form in sync.
"""
import os
import json
import re
import uuid
from datetime import datetime
from typing import Annotated, TypedDict

from dotenv import load_dotenv
load_dotenv()  # MUST run before ChatGroq() reads GROQ_API_KEY below

from langchain_groq import ChatGroq
from langchain_core.tools import tool
from langgraph.graph import StateGraph, END
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition

from sqlalchemy.orm import Session
from .models import Interaction, HCP, SentimentEnum
from .database import SessionLocal

# NOTE: gemma2-9b-it was decommissioned by Groq, and its originally-recommended
# replacement (llama-3.1-8b-instant / llama-3.3-70b-versatile) has since ALSO
# been deprecated (announced June 17, 2026). Using Groq's current
# recommendation instead: the openai/gpt-oss family. See
# https://console.groq.com/docs/deprecations for the live list if this
# changes again.
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
if not GROQ_API_KEY:
    raise RuntimeError(
        "GROQ_API_KEY is not set. Create backend/.env from .env.example and "
        "add your key from https://console.groq.com/keys, then restart uvicorn."
    )

llm = ChatGroq(
    model="openai/gpt-oss-20b",  # fast/cheap — used for structured extraction
    api_key=GROQ_API_KEY,
    temperature=0,
)

# Agentic/context model — handles the conversational tool-calling loop and
# follow-up suggestions.
llm_context = ChatGroq(
    model="openai/gpt-oss-120b",
    api_key=GROQ_API_KEY,
    temperature=0,
)


def _db() -> Session:
    return SessionLocal()


def _parse_llm_json(content: str) -> dict | None:
    """Robustly pull a JSON object out of an LLM response, tolerating
    markdown code fences, leading/trailing commentary, etc. Returns None if
    no valid JSON object can be found."""
    match = re.search(r"\{.*\}", content, re.DOTALL)
    if not match:
        return None
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError:
        return None


# ---------------------------------------------------------------------------
# Tool 1 (required): Log Interaction
# ---------------------------------------------------------------------------
@tool
def log_interaction(free_text: str, hcp_name: str = "") -> str:
    """Create a new HCP interaction record from free-form text (typed or
    transcribed voice note). Uses the LLM to extract structured entities
    (HCP name, topics, materials/samples, sentiment, outcomes) and saves a
    new interaction row.

    Args:
        free_text: The rep's raw description of the interaction.
        hcp_name: Optional HCP name if already known from the form.
    """
    extraction_prompt = f"""Extract structured data from this field rep note about a
doctor (HCP) interaction. Return ONLY valid JSON, no markdown, no preamble, with keys:
hcp_name, topics_discussed, materials_shared (array), samples_distributed (array),
sentiment (one of: positive, neutral, negative), outcomes, follow_up_actions (array).

Note: "{free_text}"
Known HCP name (use if note doesn't override it): "{hcp_name}"
"""
    resp = llm.invoke(extraction_prompt)
    data = _parse_llm_json(resp.content)
    if data is None:
        data = {
            "hcp_name": hcp_name or "Unknown HCP",
            "topics_discussed": free_text,
            "materials_shared": [],
            "samples_distributed": [],
            "sentiment": "neutral",
            "outcomes": "",
            "follow_up_actions": [],
        }
    def _as_text(value):
        if isinstance(value, list):
            return "; ".join(str(v) for v in value)
        return value or ""

    data["topics_discussed"] = _as_text(data.get("topics_discussed"))
    data["outcomes"] = _as_text(data.get("outcomes"))

    db = _db()
    try:
        interaction = Interaction(
            id=str(uuid.uuid4()),
            hcp_id=str(uuid.uuid4()),
            hcp_name=data.get("hcp_name", hcp_name or "Unknown HCP"),
            interaction_type="Meeting",
            interaction_time=datetime.utcnow(),
            attendees=[],
            topics_discussed=data.get("topics_discussed", ""),
            materials_shared=data.get("materials_shared", []),
            samples_distributed=data.get("samples_distributed", []),
            sentiment=SentimentEnum(data.get("sentiment", "neutral")),
            outcomes=data.get("outcomes", ""),
            follow_up_actions=data.get("follow_up_actions", []),
            raw_source_text=free_text,
        )
        db.add(interaction)
        db.commit()
        db.refresh(interaction)
        return f"Logged interaction {interaction.id} for {interaction.hcp_name}: {json.dumps(data)}"
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Tool 2 (required): Edit Interaction
# ---------------------------------------------------------------------------
@tool
def edit_interaction(interaction_id: str, field: str, new_value: str) -> str:
    """Modify a single field on an already-logged interaction, e.g. correcting
    sentiment, adding a missed topic, or updating outcomes/follow-ups.

    Args:
        interaction_id: The ID of the interaction to edit.
        field: One of topics_discussed, sentiment, outcomes, follow_up_actions,
            materials_shared, samples_distributed.
        new_value: The new value (JSON-encoded string for list fields).
    """
    db = _db()
    try:
        row = db.query(Interaction).filter(Interaction.id == interaction_id).first()
        if not row:
            return f"No interaction found with id {interaction_id}"
        if field in ("materials_shared", "samples_distributed", "follow_up_actions"):
            try:
                setattr(row, field, json.loads(new_value))
            except Exception:
                setattr(row, field, [new_value])
        elif field == "sentiment":
            setattr(row, field, SentimentEnum(new_value.strip().strip('"').strip("'").lower()))
        else:
            setattr(row, field, new_value)
        row.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(row)
        updated_data = {
            "hcp_name": row.hcp_name,
            "topics_discussed": row.topics_discussed,
            "materials_shared": row.materials_shared,
            "samples_distributed": row.samples_distributed,
            "sentiment": row.sentiment.value if row.sentiment else "neutral",
            "outcomes": row.outcomes,
            "follow_up_actions": row.follow_up_actions,
        }
        return f"Updated {field} on interaction {interaction_id}: {json.dumps(updated_data)}"
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Tool 3: Get HCP History
# ---------------------------------------------------------------------------
@tool
def get_hcp_history(hcp_name: str, limit: int = 5) -> str:
    """Retrieve the most recent past interactions logged for a given HCP,
    used to give the rep context before/while logging a new visit.

    Args:
        hcp_name: Name of the HCP to look up.
        limit: Max number of past interactions to return.
    """
    db = _db()
    try:
        rows = (
            db.query(Interaction)
            .filter(Interaction.hcp_name.ilike(f"%{hcp_name}%"))
            .order_by(Interaction.interaction_time.desc())
            .limit(limit)
            .all()
        )
        if not rows:
            return f"No prior interactions found for {hcp_name}."
        summary = [
            f"{r.interaction_time.date()}: {r.topics_discussed} (sentiment: {r.sentiment})"
            for r in rows
        ]
        return "\n".join(summary)
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Tool 4: Suggest Follow-ups
# ---------------------------------------------------------------------------
@tool
def suggest_followups(interaction_id: str) -> str:
    """Given a logged interaction, ask the LLM to propose 2-4 concrete
    follow-up actions (e.g. schedule next visit, send literature, add to
    advisory board list) tailored to sentiment and topics discussed.

    Args:
        interaction_id: The interaction to generate suggestions for.
    """
    db = _db()
    try:
        row = db.query(Interaction).filter(Interaction.id == interaction_id).first()
        if not row:
            return f"No interaction found with id {interaction_id}"
        prompt = f"""HCP interaction summary:
Topics: {row.topics_discussed}
Sentiment: {row.sentiment}
Outcomes: {row.outcomes}

Suggest 2-4 short, specific follow-up actions for the field rep. Return as a
plain bullet list, no extra commentary."""
        resp = llm_context.invoke(prompt)
        return resp.content
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Tool 5: Sentiment & Entity Analysis
# ---------------------------------------------------------------------------
@tool
def analyze_sentiment_entities(text: str) -> str:
    """Run standalone sentiment classification and entity extraction (drugs,
    products, competitor mentions) over a chunk of text — useful when the
    rep pastes a longer note or transcribed voice memo before deciding how
    to log it.

    Args:
        text: The text to analyze.
    """
    prompt = f"""Analyze this field rep note. Return ONLY JSON with keys:
sentiment (positive/neutral/negative), products_mentioned (array),
competitors_mentioned (array), key_entities (array).

Text: "{text}"
"""
    resp = llm.invoke(prompt)
    return resp.content


TOOLS = [
    log_interaction,
    edit_interaction,
    get_hcp_history,
    suggest_followups,
    analyze_sentiment_entities,
]

llm_with_tools = llm_context.bind_tools(TOOLS)


class AgentState(TypedDict):
    messages: Annotated[list, add_messages]


def call_model(state: AgentState):
    system = {
        "role": "system",
        "content": (
            "You are the AI assistant embedded in an HCP CRM 'Log Interaction' "
            "screen. Use your tools to log interactions, edit them, pull HCP "
            "history, suggest follow-ups, and analyze sentiment/entities. "
            "Always confirm to the rep in plain language what you did. "
            "Whenever a tool call creates, edits, or looks up an interaction, "
            "always state its interaction ID clearly in your reply (e.g. "
            "'Interaction ID: 13014740-...'), so the rep can reference it "
            "later for edits or follow-ups."
        ),
    }
    resp = llm_with_tools.invoke([system, *state["messages"]])
    return {"messages": [resp]}


graph = StateGraph(AgentState)
graph.add_node("agent", call_model)
graph.add_node("tools", ToolNode(TOOLS))
graph.set_entry_point("agent")
graph.add_conditional_edges("agent", tools_condition)
graph.add_edge("tools", "agent")
graph.add_edge("agent", END)

hcp_agent = graph.compile()


def _extract_json_from_tool_messages(messages) -> dict | None:
    """Scan tool outputs in the agent's run for embedded JSON (produced by
    log_interaction / analyze_sentiment_entities / suggest_followups) so the
    frontend form can be auto-populated from whatever the agent extracted,
    regardless of which tool it decided to call."""
    for msg in reversed(messages):
        # ToolMessage objects expose .content (string) and .name (tool name)
        name = getattr(msg, "name", None)
        content = getattr(msg, "content", None)
        if not content or name not in (
            "log_interaction",
            "analyze_sentiment_entities",
            "edit_interaction",
        ):
            continue
        # log_interaction returns "Logged interaction <id> for <name>: {json}"
        parsed = _parse_llm_json(content)
        if parsed is not None:
            return parsed
    return None


def run_agent(user_message: str, history: list | None = None) -> dict:
    """Runs the agent and returns both the conversational reply AND any
    structured fields it extracted, so the caller (FastAPI) can hand the
    structured part straight to the frontend form.
    """
    history = history or []
    messages = history + [{"role": "user", "content": user_message}]
    result = hcp_agent.invoke({"messages": messages})
    reply = result["messages"][-1].content
    extracted_fields = _extract_json_from_tool_messages(result["messages"])
    return {"reply": reply, "extracted_fields": extracted_fields}
