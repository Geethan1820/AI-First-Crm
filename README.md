# AI-First CRM — HCP Log Interaction Module

> A split-screen, AI-driven CRM system where a **LangGraph + Groq LLM agent** automatically fills a structured form from natural language meeting notes typed into an AI chat panel.

---

## Overview

Traditional CRM systems require sales representatives to manually fill out form fields after every doctor visit. This project replaces that workflow with an **AI-First approach**:

1. The rep types natural language notes into the **AI Assistant chat** (right panel).
2. A **LangGraph agent** detects the intent and routes to one of **5 dedicated tools**.
3. The LLM extracts and structures the data into **10 CRM fields**.
4. The **left panel form auto-populates in real-time** — completely read-only, driven only by AI.
5. The rep reviews and clicks **Save Interaction** to commit to the database.

---

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | React 18, Redux Toolkit, Vite, Vanilla CSS |
| Backend | FastAPI, Python 3.10+ |
| AI Agent | LangGraph (StateGraph), LangChain |
| LLM | Groq API — `gemma2-9b-it` + `llama-3.1-8b-instant` (JSON mode) |
| Database | SQLAlchemy + SQLite (zero-setup, upgradeable to PostgreSQL) |

---

## Architecture

```
React Frontend (Vite)
       │
       │  POST /chat  { message, current_form_data }
       ▼
FastAPI Backend
       │
       ▼
LangGraph Agent
  ┌─────────────────────┐
  │  Node 1             │
  │  Intent Classifier  │  ← keyword routing
  └────────┬────────────┘
           │ selected_tool
  ┌────────▼────────────┐
  │  Node 2             │
  │  Tool Executor      │  ← calls the right tool
  └────────┬────────────┘
           │
  ┌────────▼──────────────────────────────┐
  │  Tool 1: Log Interaction              │
  │  Tool 2: Edit Interaction             │  ← Groq LLM
  │  Tool 3: Search HCP History           │
  │  Tool 4: Clarify Missing Information  │
  │  Tool 5: Next Best Action             │
  └───────────────────────────────────────┘
           │
           ▼
  { reply, extracted_data, tool_used }
           │
           ▼
  Redux updates form state → Left panel renders
```

---

## LangGraph Tools

| # | Tool | Triggered By | What It Does |
|---|---|---|---|
| 1 | **Log Interaction** | Full meeting notes | Extracts all 10 fields from natural language into the form |
| 2 | **Edit Interaction** | "Correction…", "Actually…", "Wrong name…" | Updates only the fields mentioned, preserves the rest |
| 3 | **Search HCP History** | "Show previous…", "History of Dr. X" | Queries DB for past interactions with the named doctor |
| 4 | **Clarify Missing Info** | Vague/incomplete messages | Identifies missing mandatory fields and asks targeted questions |
| 5 | **Next Best Action** | "What next?", "Recommend…", "Suggest…" | Generates 3 AI-recommended follow-up actions |

---

## Form Fields (AI-Populated, Read-Only)

```
HCP Name          | Interaction Type
Date              | Time
Attendees
Topics Discussed
Materials Shared  | Observed Sentiment
Outcomes / Decisions
Follow-up Actions (Next Steps)
```

---

## Quick Start

### Prerequisites
- Python 3.10+
- Node.js 18+
- A free [Groq API Key](https://console.groq.com/)

---

### 1 — Backend Setup

```bash
cd backend

# Create and activate virtual environment
python -m venv venv

# Windows
venv\Scripts\activate
# macOS/Linux
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Configure API key
cp .env.example .env
# → Open backend/.env and paste your GROQ_API_KEY
```

**`backend/.env`**
```env
GROQ_API_KEY=gsk_your_actual_groq_api_key_here
```

```bash
# Start backend server
uvicorn main:app --reload --port 8000
```

Backend → `http://localhost:8000`  
Swagger API Docs → `http://localhost:8000/docs`

---

### 2 — Frontend Setup

```bash
cd frontend

npm install
npm run dev
```

Frontend → `http://localhost:5173`

---

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/chat` | Main agent endpoint. Sends message + form state, receives AI reply + updated fields + tool used |
| `POST` | `/save-interaction` | Persists the verified form to the database |
| `GET` | `/interactions` | Returns all saved interaction records |
| `GET` | `/hcp-history/{name}` | Filters past interactions by doctor name |
| `GET` | `/hcps` | Lists seeded sample HCP records |

---

## Example Usage

**Log a meeting:**
> "Today I met Dr. Smith at Apollo Hospital. We discussed CardioVasc Pro efficacy. The sentiment was positive and I shared the product brochure."

**Edit a field:**
> "Actually the doctor's name was Dr. Johnson, not Dr. Smith."

**Search history:**
> "Show previous interactions with Dr. Smith."

**Get recommendations:**
> "What should I do next after this meeting?"

**Clarify missing info:**
> "Met a doctor today." ← AI asks which doctor, what was discussed, etc.

---

## Project Structure

```
AICRMProject/
├── backend/
│   ├── main.py          # FastAPI app & all endpoints
│   ├── agent.py         # LangGraph StateGraph — 2-node pipeline
│   ├── tools.py         # All 5 LangGraph tool implementations
│   ├── models.py        # SQLAlchemy ORM models (HCP, Interaction)
│   ├── schemas.py       # Pydantic request/response schemas
│   ├── database.py      # DB engine + session setup
│   ├── requirements.txt # Python dependencies
│   └── .env.example     # API key template
└── frontend/
    ├── src/
    │   ├── App.jsx
    │   ├── index.css              # All styles
    │   ├── components/
    │   │   ├── InteractionPage.jsx  # Layout + header + history modal
    │   │   ├── InteractionForm.jsx  # Left panel — read-only form
    │   │   └── ChatPanel.jsx        # Right panel — AI chat interface
    │   └── store/
    │       ├── store.js             # Redux store setup
    │       └── interactionSlice.js  # All async thunks + state reducers
    ├── index.html
    ├── package.json
    └── vite.config.js
```
