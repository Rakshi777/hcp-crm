from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional

from .database import Base, engine, get_db
from .models import Interaction
from .agent import run_agent, log_interaction, edit_interaction

Base.metadata.create_all(bind=engine)

app = FastAPI(title="AI-First HCP CRM API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    message: str
    history: Optional[list] = None


class InteractionForm(BaseModel):
    hcp_name: str
    interaction_type: str = "Meeting"
    topics_discussed: str = ""
    sentiment: str = "neutral"
    outcomes: str = ""


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/chat")
def chat(req: ChatRequest):
    """Conversational entry point — routes to the LangGraph agent, which
    decides which of the 5 tools to invoke. Returns both a conversational
    reply and (when the agent extracted structured data) an
    `extracted_fields` object the frontend binds directly onto the form,
    so a rep never has to manually copy what they just said in chat."""
    result = run_agent(req.message, req.history)
    return result


@app.post("/interactions/from-form")
def create_from_form(form: InteractionForm):
    """Structured-form entry point — calls the log_interaction tool directly
    so both UI modes (form + chat) share the same underlying logic."""
    free_text = (
        f"Met {form.hcp_name} ({form.interaction_type}). "
        f"Topics: {form.topics_discussed}. Sentiment: {form.sentiment}. "
        f"Outcomes: {form.outcomes}."
    )
    result = log_interaction.invoke({"free_text": free_text, "hcp_name": form.hcp_name})
    return {"result": result}


@app.get("/interactions")
def list_interactions(db: Session = Depends(get_db)):
    rows = db.query(Interaction).order_by(Interaction.interaction_time.desc()).all()
    return [
        {
            "id": r.id,
            "hcp_name": r.hcp_name,
            "interaction_type": r.interaction_type,
            "interaction_time": r.interaction_time,
            "topics_discussed": r.topics_discussed,
            "sentiment": r.sentiment,
            "outcomes": r.outcomes,
            "follow_up_actions": r.follow_up_actions,
        }
        for r in rows
    ]


@app.patch("/interactions/{interaction_id}")
def edit(interaction_id: str, field: str, new_value: str):
    result = edit_interaction.invoke(
        {"interaction_id": interaction_id, "field": field, "new_value": new_value}
    )
    return {"result": result}
