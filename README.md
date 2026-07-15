# AI-First CRM — HCP Module: Log Interaction Screen

A conversational + structured-form interface for field representatives to log
interactions with Healthcare Professionals (HCPs), backed by a LangGraph agent
running on Groq-hosted LLMs.

## Stack

| Layer      | Tech |
|------------|------|
| Frontend   | React 18 + Redux Toolkit, Google Inter font |
| Backend    | Python, FastAPI |
| AI Agent   | LangGraph (`StateGraph` + `ToolNode`) |
| LLMs       | Groq `openai/gpt-oss-20b` (extraction/tools), `openai/gpt-oss-120b` (conversation/context) |
| Database   | Postgres/MySQL via SQLAlchemy (defaults to local SQLite if `DATABASE_URL` unset, so it runs with zero setup) |

## Why this design

The screen offers two entry points into the **same** underlying logic:
1. A structured form (left) for reps who prefer clicking through fields.
2. A chat interface (right) for reps who'd rather just describe the visit
   in plain language ("Met Dr. Smith, discussed Product X efficacy...").

Both paths call the same LangGraph tool (`log_interaction`), so the data
model and downstream automation stay consistent regardless of how the rep
chose to enter it.

## LangGraph agent — role & tools

The agent (`backend/app/agent.py`) is the reasoning layer behind the chat
panel. Given a rep's free-text message, it decides which tool(s) to call —
log a new visit, correct an existing one, pull an HCP's history for context,
draft follow-up suggestions, or just analyze a note's sentiment/entities —
then replies conversationally confirming what it did. It is built as an
explicit `StateGraph` (agent node ⇄ tool node) rather than a single prompt,
so each tool call is auditable and independently testable.

**Tools (5):**

1. **`log_interaction`** *(required)* — Sends the rep's free text to the
   Groq LLM with an extraction prompt, gets back structured JSON (HCP name,
   topics, materials/samples, sentiment, outcomes, follow-ups), and writes a
   new `Interaction` row.
2. **`edit_interaction`** *(required)* — Patches a single field on an
   already-logged interaction (e.g. correcting sentiment or adding a missed
   topic) by `interaction_id`.
3. **`get_hcp_history`** — Pulls the N most recent past interactions for a
   named HCP, so the agent (and rep) have context before logging a new one.
4. **`suggest_followups`** — Asks the LLM to propose 2–4 concrete next steps
   based on the topics/sentiment/outcomes of a specific interaction.
5. **`analyze_sentiment_entities`** — Standalone sentiment + entity
   (products/competitors) extraction over a raw note or transcribed voice
   memo, useful before deciding how to log it.

## Full setup guide (step by step)

### Prerequisites
- **Python 3.12** specifically (3.10–3.13 all work; avoid 3.14 for now — some
  pinned wheels lag behind brand-new Python releases, which is likely what
  caused the "3.14 vs 3.12" issue in your notes).
- **Node.js 18+** for the frontend.
- A free Groq API key from https://console.groq.com/keys.

### 1. Backend

```bash
cd backend

# Create and activate a virtual environment — this is what fixes
# "uvicorn not recognized" and "No module named fastapi": those happen when
# packages install into a *different* Python than the one running uvicorn.
python3.12 -m venv venv
source venv/bin/activate          # Windows (cmd):        venv\Scripts\activate.bat
                                   # Windows (PowerShell): venv\Scripts\Activate.ps1

# Confirm you're inside the venv — should print a path ending in venv/bin/python
which python                      # Windows: where python

pip install --upgrade pip
pip install -r requirements.txt

# Add your Groq key
cp .env.example .env
# then open .env and paste: GROQ_API_KEY=gsk_...

uvicorn app.main:app --reload --port 8000
```

Verify it's running: open http://localhost:8000/health — should return
`{"status":"ok"}`. Then sanity-check the agent directly:

```bash
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "Met Dr. Smith, discussed Product X efficacy, positive sentiment, shared brochure"}'
```

You should get back JSON containing a `reply` and an `extracted_fields`
object. If this works, the backend + agent + Groq + DB pipeline is fully
wired — any remaining issue is frontend-only.

### 2. Frontend

Open a **second terminal** (leave uvicorn running in the first):

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. Type a message in the right-hand chat panel and
press Enter — the left-hand form should auto-fill from the agent's response.

### 3. Confirm both entry points write to the same DB

```bash
curl http://localhost:8000/interactions
```

Should list interactions logged from both the form ("Log Interaction"
button) and the chat panel.

## API endpoints

| Method | Path | Purpose |
|--------|------|---------|
| POST | `/chat` | Send a free-text message to the LangGraph agent; returns `{reply, extracted_fields}` |
| POST | `/interactions/from-form` | Log an interaction from the structured form |
| GET  | `/interactions` | List logged interactions |
| PATCH | `/interactions/{id}` | Edit a field on a logged interaction |

## Chat → form auto-fill

The `/chat` response includes both a conversational `reply` and, when the
agent's `log_interaction` or `analyze_sentiment_entities` tool ran, an
`extracted_fields` object (HCP name, topics, sentiment, outcomes, follow-ups,
materials/samples). The Redux slice (`sendChatMessage.fulfilled`) writes these
straight onto `state.form`, so a rep who describes a visit in the chat panel
sees the structured form on the left populate automatically — no retyping,
and both entry points stay in sync.

## Troubleshooting (errors you've already hit + how they're fixed here)

| Symptom | Cause | Fix in this project |
|---|---|---|
| `'uvicorn' is not recognized` | uvicorn installed outside the active venv | Always activate the venv *before* `pip install` and *before* running `uvicorn`; confirm with `which python` |
| `No module named fastapi` | Same as above — wrong interpreter | Same fix; check `which python` / `where python` points inside `venv` |
| Python 3.14 vs 3.12 conflicts | Some pinned wheels don't yet have 3.14 builds | Use `python3.12 -m venv venv` explicitly |
| Groq error: `gemma2-9b-it` decommissioned | Model retired by Groq | Already swapped to `openai/gpt-oss-20b` / `openai/gpt-oss-120b` in `agent.py` |
| Auth/`401` error calling Groq, or silent `None` key | `.env` never loaded | `agent.py` now calls `load_dotenv()` at import time and raises a clear `RuntimeError` at startup if `GROQ_API_KEY` is missing, instead of failing silently mid-request |
| Form doesn't auto-fill after chatting | Agent's extracted JSON never reached Redux | `/chat` now returns `extracted_fields`; the Redux slice writes them onto `state.form` in `sendChatMessage.fulfilled` |
| `pip install` dependency conflicts | Old pins (`langgraph==0.2.34`, `langchain==0.3.3`) vs. current `langchain-groq` | `requirements.txt` now uses current, mutually-compatible version ranges (`langgraph>=1.2`, `langchain>=1.3`, `langchain-groq>=1.1`) |
| `JSONDecodeError` parsing the LLM's extraction output | Model wrapped JSON in markdown fences / commentary | `_parse_llm_json()` in `agent.py` now regex-extracts the `{...}` block instead of naive string stripping |
| CORS error in browser console | Frontend origin not whitelisted | `main.py` already allows `http://localhost:5173` and `:3000` — if you changed the Vite port, add it to `allow_origins` |

## Notes / assumptions

- Defaults to SQLite for a zero-config demo; point `DATABASE_URL` at Postgres
  or MySQL for production use — models are plain SQLAlchemy and portable.
- Voice-note summarization button is stubbed in the UI (requires consent +
  a speech-to-text step) but wires into the same `log_interaction` tool once
  transcribed text is available.
- **Model note:** `gemma2-9b-it` is decommissioned on Groq. Its originally
  suggested replacements, `llama-3.1-8b-instant` / `llama-3.3-70b-versatile`,
  have *also* since been deprecated (announced June 17, 2026). This project
  now uses `openai/gpt-oss-20b` for structured extraction (fast, cheap,
  deterministic with `temperature=0`) and `openai/gpt-oss-120b` for the
  conversational agent loop and follow-up suggestions. Check
  https://console.groq.com/docs/deprecations before your recording if time
  has passed, in case this shifts again.
