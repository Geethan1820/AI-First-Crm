AI-First CRM HCP Module – Log Interaction Screen

An AI-powered Healthcare Professional (HCP) Customer Relationship Management (CRM) module that enables field representatives to log doctor interactions using natural language. Built with React, Redux, FastAPI, LangGraph, Groq LLM, and SQLAlchemy, the system automatically converts conversational notes into structured CRM records.

Project Objective

This project implements an AI-First CRM workflow where users interact with an AI Assistant instead of manually filling CRM forms.

The AI Assistant:

Understands natural language interaction notes
Extracts structured CRM data
Automatically populates a read-only interaction form
Allows conversational editing of existing records
Retrieves HCP interaction history
Identifies missing information
Recommends next best actions

This approach reduces manual data entry and improves the efficiency of healthcare field representatives.

Key Features
AI-Controlled Form Population

Users do not manually fill the form.

Interaction details are extracted from chat conversations and automatically populated into the CRM form.

LangGraph Agent Workflow

A LangGraph-powered agent determines user intent and routes requests to the appropriate tool.

Five AI Tools
1. Log Interaction

Converts natural language meeting notes into structured CRM interaction records.

2. Edit Interaction

Updates existing interaction fields through conversational corrections.

3. Search HCP History

Retrieves previous interactions with a specific healthcare professional.

4. Clarify Missing Information

Detects incomplete interaction details and requests additional information.

5. Next Best Action Recommendation

Provides AI-generated follow-up recommendations based on interaction context.

Technology Stack
Frontend
React
Redux Toolkit
Vite
Inter Font
Backend
FastAPI
Python
SQLAlchemy
AI Layer
LangGraph
LangChain
Groq API
Gemma2-9B-IT
Database
SQLite (Default)
PostgreSQL Compatible
AI-First Workflow
User Chat Input
       ↓
AI Assistant
       ↓
LangGraph Agent
       ↓
Tool Selection
       ↓
Groq LLM Processing
       ↓
Structured CRM Data
       ↓
Redux State Update
       ↓
Read-Only Interaction Form
       ↓
Save Interaction
Assignment Requirements Covered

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

✅ Read-Only CRM Form

✅ Split-Screen User Interface
