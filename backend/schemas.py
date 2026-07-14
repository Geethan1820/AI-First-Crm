from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime

class InteractionData(BaseModel):
    """
    Standardized extracted interaction structure.
    Matched exactly to the 10 required CRM form fields.
    """
    hcp_name: Optional[str] = Field(default="", description="Name of Healthcare Professional (e.g. Dr. Smith)")
    interaction_type: Optional[str] = Field(default="", description="Meeting, Phone Call, or Email")
    date: Optional[str] = Field(default="", description="Date of interaction (YYYY-MM-DD or readable date)")
    time: Optional[str] = Field(default="", description="Time of interaction (e.g. 10:30 AM)")
    attendees: Optional[str] = Field(default="", description="List of attendees present")
    topics_discussed: Optional[str] = Field(default="", description="Summary of key discussion topics")
    materials_shared: Optional[str] = Field(default="", description="Materials, brochures, or samples provided")
    sentiment: Optional[str] = Field(default="", description="Observed sentiment: Positive, Neutral, or Negative")
    outcomes: Optional[str] = Field(default="", description="Agreements or results from the interaction")
    follow_up_actions: Optional[str] = Field(default="", description="Next steps or follow up tasks")
    summary: Optional[str] = Field(default="", description="Short overall executive summary of interaction")


class ChatRequest(BaseModel):
    """
    Incoming chat payload containing the user's prompt and current form state.
    Sending current_form_data ensures Edit Interaction updates only target fields.
    """
    message: str = Field(..., description="User's input message or meeting note")
    current_form_data: Optional[InteractionData] = Field(
        default=None, 
        description="Existing populated form state for editing and context retention"
    )


class ChatResponse(BaseModel):
    """
    AI assistant chat output payload returning reply, updated form data, and tool executed.
    """
    reply: str = Field(..., description="Assistant conversation text")
    extracted_data: InteractionData = Field(..., description="Updated structured form fields")
    tool_used: str = Field(..., description="Name of the LangGraph tool executed")


class InteractionCreate(InteractionData):
    """Payload to save interaction into database."""
    pass


class InteractionResponse(InteractionData):
    """Response returned after saving interaction."""
    id: int
    created_at: datetime

    class Config:
        from_attributes = True


class HCPResponse(BaseModel):
    """Simple HCP item schema."""
    id: int
    name: str
    specialization: Optional[str] = None
    hospital: Optional[str] = None

    class Config:
        from_attributes = True
