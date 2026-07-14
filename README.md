# AI-First CRM HCP Module – Log Interaction Screen

## Overview

This project is an AI-powered Healthcare Professional (HCP) Customer Relationship Management (CRM) module designed to simplify and automate interaction logging for pharmaceutical and life science field representatives.

Instead of manually filling CRM forms, users interact with an AI Assistant using natural language. The AI Assistant, powered by LangGraph and Groq LLM, understands the conversation, extracts relevant interaction details, and automatically populates a structured CRM form.

The solution follows an AI-First approach, where conversational AI becomes the primary interface and the CRM form acts as a structured representation of AI-generated data.

---

## Business Problem

Traditional CRM systems require field representatives to manually enter interaction details after every doctor visit, which can be time-consuming, repetitive, and prone to errors.

This project addresses that challenge by enabling users to:

- Log interactions through natural language conversations.
- Automatically extract and structure CRM data.
- Update interaction records through conversational corrections.
- Retrieve previous HCP interaction history.
- Receive AI-driven recommendations for follow-up actions.
- Reduce manual data entry and improve data quality.

---

## Key Features

### AI-Controlled Form Population
Users do not manually fill the CRM form. All fields are automatically populated through conversations with the AI Assistant.

### Conversational Interaction Logging
Field representatives can describe meetings naturally, and the system extracts structured interaction details.

### Conversational Editing
Users can modify previously extracted information using simple correction prompts.

### HCP Interaction History
Users can retrieve previous interactions with a specific healthcare professional.

### Intelligent Data Validation
The AI identifies missing information and asks follow-up questions to ensure complete interaction records.

### Next Best Action Recommendations
The system provides AI-generated recommendations for future engagement and follow-up activities.

---

## LangGraph Agent Tools

### 1. Log Interaction
Extracts structured CRM information from natural language meeting notes and automatically populates the interaction form.

### 2. Edit Interaction
Updates specific fields in an existing interaction record while preserving all unchanged information.

### 3. Search HCP History
Retrieves and summarizes previous interactions associated with a healthcare professional.

### 4. Clarify Missing Information
Detects incomplete interaction details and requests additional information from the user.

### 5. Next Best Action Recommendation
Generates intelligent follow-up recommendations based on interaction context and outcomes.

---

## Technology Stack

### Frontend
- React
- Redux Toolkit
- Vite
- Inter Font

### Backend
- FastAPI
- Python
- SQLAlchemy

### AI Layer
- LangGraph
- LangChain
- Groq API
- Gemma2-9B-IT

### Database
- SQLite
- PostgreSQL Compatible

---

## AI-First Workflow

```text
User Input
    ↓
AI Assistant
    ↓
LangGraph Agent
    ↓
Tool Selection
    ↓
Groq LLM Processing
    ↓
Structured CRM Data Extraction
    ↓
Redux State Update
    ↓
Auto-Populated Read-Only Form
    ↓
Save Interaction
```

---

## Assignment Requirements Coverage

✅ React Frontend

✅ Redux State Management

✅ FastAPI Backend

✅ LangGraph Agent Framework

✅ Groq LLM Integration

✅ SQL Database Integration

✅ Five LangGraph Tools

✅ AI-Driven Form Population

✅ Conversational Editing

✅ HCP Interaction History

✅ Read-Only Interaction Form

✅ Split-Screen User Interface

---

## Project Objective

The objective of this project is to demonstrate how AI Agents and Large Language Models can transform traditional CRM workflows into intelligent, conversational experiences.

By combining LangGraph, Groq LLM, FastAPI, React, and Redux, the system provides an AI-First CRM experience where users focus on conversations while the AI manages structured data capture and interaction management.
