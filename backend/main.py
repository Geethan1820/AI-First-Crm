import os
from typing import List
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

from database import engine, Base, get_db
from models import HCP, Interaction
from schemas import (
    ChatRequest, 
    ChatResponse, 
    InteractionCreate, 
    InteractionResponse, 
    HCPResponse,
    InteractionData
)
from agent import run_agent

# Create Database tables automatically on startup
Base.metadata.create_all(bind=engine)

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Seed sample HCP doctor records into DB for demo search testing."""
    db = next(get_db())
    if db.query(HCP).count() == 0:
        sample_hcps = [
            HCP(name="Dr. Smith", specialization="Cardiology", hospital="Apollo Hospital"),
            HCP(name="Dr. John", specialization="Oncology", hospital="City General Hospital"),
            HCP(name="Dr. Patel", specialization="Neurology", hospital="Max Healthcare")
        ]
        db.add_all(sample_hcps)
        db.commit()
    db.close()
    yield

app = FastAPI(
    title="AI-First CRM HCP Log Interaction Module",
    description="Backend API powered by FastAPI, LangGraph, Groq (gemma2-9b-it), and SQLAlchemy",
    version="1.0.0",
    lifespan=lifespan
)

# Enable CORS for frontend communication
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def read_root():
    return {"message": "AI-First CRM HCP Module Backend is running active!"}


# ==========================================
# ENDPOINT 1: AI Chat Router with LangGraph
# ==========================================
@app.post("/chat", response_model=ChatResponse)
def chat_with_agent(payload: ChatRequest):
    """
    Receives user message and current_form_data.
    Executes LangGraph tool routing workflow and returns updated form data + tool_used.
    """
    if not payload.message.strip():
        raise HTTPException(status_code=400, detail="Message content cannot be empty.")
    
    current_dict = payload.current_form_data.model_dump() if payload.current_form_data else None

    # Call LangGraph Agent
    result = run_agent(
        user_message=payload.message,
        current_form_data=current_dict
    )

    # Convert extracted dictionary to Pydantic schema
    extracted_obj = InteractionData(**result["extracted_data"])

    return ChatResponse(
        reply=result["reply"],
        extracted_data=extracted_obj,
        tool_used=result["tool_used"]
    )


# ==========================================
# ENDPOINT 2: Save Verified Interaction
# ==========================================
@app.post("/save-interaction", response_model=InteractionResponse, status_code=status.HTTP_201_CREATED)
def save_interaction(interaction_in: InteractionCreate, db: Session = Depends(get_db)):
    """
    Persists verified interaction details into the SQLite/PostgreSQL database.
    This is an explicit user action performed after review.
    Includes deduplication: skips save if an identical record (same HCP + date + topics) exists.
    """
    if not interaction_in.hcp_name.strip():
        raise HTTPException(status_code=400, detail="HCP Name is required before saving interaction.")

    if not (interaction_in.date or "").strip():
        raise HTTPException(status_code=400, detail="Date is required before saving interaction.")

    # Deduplication check: prevent saving the exact same interaction twice
    existing = db.query(Interaction).filter(
        Interaction.hcp_name.ilike(interaction_in.hcp_name.strip()),
        Interaction.date == (interaction_in.date or "").strip(),
        Interaction.topics_discussed == (interaction_in.topics_discussed or "").strip()
    ).first()

    if existing:
        # Update the existing record instead of creating a duplicate
        existing.interaction_type = interaction_in.interaction_type or existing.interaction_type
        existing.time = interaction_in.time or existing.time
        existing.attendees = interaction_in.attendees or existing.attendees
        existing.materials_shared = interaction_in.materials_shared or existing.materials_shared
        existing.sentiment = interaction_in.sentiment or existing.sentiment
        existing.outcomes = interaction_in.outcomes or existing.outcomes
        existing.follow_up_actions = interaction_in.follow_up_actions or existing.follow_up_actions
        existing.summary = interaction_in.summary or existing.summary
        db.commit()
        db.refresh(existing)
        return existing

    new_interaction = Interaction(
        hcp_name=interaction_in.hcp_name,
        interaction_type=interaction_in.interaction_type,
        date=interaction_in.date,
        time=interaction_in.time,
        attendees=interaction_in.attendees,
        topics_discussed=interaction_in.topics_discussed,
        materials_shared=interaction_in.materials_shared,
        sentiment=interaction_in.sentiment,
        outcomes=interaction_in.outcomes,
        follow_up_actions=interaction_in.follow_up_actions,
        summary=interaction_in.summary
    )
    
    db.add(new_interaction)
    db.commit()
    db.refresh(new_interaction)

    return new_interaction


# ==========================================
# ENDPOINT 3: List All Saved Interactions
# ==========================================
@app.get("/interactions", response_model=List[InteractionResponse])
def get_all_interactions(db: Session = Depends(get_db)):
    """Fetches all logged interactions from database ordered by newest first."""
    return db.query(Interaction).order_by(Interaction.id.desc()).all()


# ==========================================
# ENDPOINT 4: Search HCP History by Doctor Name
# ==========================================
@app.get("/hcp-history/{name}", response_model=List[InteractionResponse])
def get_hcp_history(name: str, db: Session = Depends(get_db)):
    """Retrieves past interactions for a specific doctor by name."""
    search_pattern = f"%{name}%"
    records = db.query(Interaction).filter(Interaction.hcp_name.ilike(search_pattern)).all()
    return records


@app.get("/hcps", response_model=List[HCPResponse])
def get_all_hcps(db: Session = Depends(get_db)):
    """Minimal helper to return available doctors."""
    return db.query(HCP).all()
