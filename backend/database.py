import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

# Database connection URL: Defaults to SQLite for simple zero-setup development.
# Can be changed to PostgreSQL via environment variable DATABASE_URL if needed.
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./crm.db")

# Create SQLAlchemy engine.
# connect_args={"check_same_thread": False} is required for SQLite in multithreaded apps like FastAPI.
if DATABASE_URL.startswith("sqlite"):
    engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
else:
    engine = create_engine(DATABASE_URL)

# Create SessionLocal class for database sessions
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Declarative base model class for all SQLAlchemy models
Base = declarative_base()

# Helper function to get database session for FastAPI endpoints
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
