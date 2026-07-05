"""
AegisOnboard Database Models
SQLAlchemy ORM models for persistence.
"""

from sqlalchemy import Column, Integer, String, Float, DateTime, Boolean, ForeignKey, JSON
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from backend.db.database import Base

class SessionDB(Base):
    __tablename__ = "sessions"

    id = Column(String, primary_key=True, index=True) # UUID or hash
    applicant_name = Column(String, nullable=True)
    status = Column(String, default="started") # started, capturing, verifying, decided
    
    # Challenge state
    current_challenge_type = Column(String, nullable=True)
    current_challenge_instruction = Column(String, nullable=True)
    current_challenge_value = Column(String, nullable=True)
    
    # Final results
    decision = Column(String, nullable=True) # approve, step_up, reject
    risk_score = Column(Float, nullable=True)
    explanation = Column(String, nullable=True)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    decided_at = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    verdicts = relationship("VerdictDB", back_populates="session", cascade="all, delete-orphan")
    audit_logs = relationship("AuditLogDB", back_populates="session", cascade="all, delete-orphan")


class VerdictDB(Base):
    __tablename__ = "verdicts"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String, ForeignKey("sessions.id"))
    
    agent_name = Column(String, index=True) # liveness, deepfake, document, device
    verdict = Column(String) # pass, fail, real, synthetic, etc.
    confidence = Column(Float)
    details = Column(JSON)
    processing_time_ms = Column(Float)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationship
    session = relationship("SessionDB", back_populates="verdicts")


class AuditLogDB(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String, ForeignKey("sessions.id"), index=True)
    
    event_index = Column(Integer) # For ordering within a session chain
    event_type = Column(String) # 'agent_verdict', 'final_decision', 'session_start'
    event_data = Column(JSON)
    
    # Hash chain
    previous_hash = Column(String)
    current_hash = Column(String)
    
    timestamp = Column(DateTime(timezone=True), server_default=func.now())

    # Relationship
    session = relationship("SessionDB", back_populates="audit_logs")
