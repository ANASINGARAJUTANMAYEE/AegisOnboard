"""
AegisOnboard Session Manager
Handles the lifecycle and state transitions of onboarding sessions.
"""

from typing import Dict, Any, List, Optional
from datetime import datetime
from sqlalchemy.orm import Session

from backend.db.models_db import SessionDB, VerdictDB
from backend.models.schemas import SessionStatus, Decision
from backend.services.audit_log import AuditLogService
from backend.utils.crypto_utils import generate_session_token

class SessionManager:
    """
    Manages onboarding sessions, tracking state transitions and persisting data.
    """
    
    @staticmethod
    def create_session(db: Session, applicant_name: str = None, metadata: Dict = None) -> SessionDB:
        """Initialize a new onboarding session."""
        session_id = generate_session_token()
        
        db_session = SessionDB(
            id=session_id,
            applicant_name=applicant_name,
            status=SessionStatus.STARTED.value
        )
        
        db.add(db_session)
        db.commit()
        db.refresh(db_session)
        
        # Log to audit trail
        AuditLogService.log_event(
            db, 
            session_id, 
            "session_start", 
            {"applicant_name": applicant_name, "metadata": metadata or {}}
        )
        
        return db_session

    @staticmethod
    def get_session(db: Session, session_id: str) -> Optional[SessionDB]:
        """Retrieve an active session."""
        return db.query(SessionDB).filter(SessionDB.id == session_id).first()

    @staticmethod
    def update_challenge(db: Session, session_id: str, challenge: Dict[str, Any]) -> SessionDB:
        """Update the active liveness challenge for a session."""
        db_session = SessionManager.get_session(db, session_id)
        if not db_session:
            return None
            
        db_session.current_challenge_type = challenge.get("type")
        db_session.current_challenge_instruction = challenge.get("instruction")
        db_session.current_challenge_value = challenge.get("value")
        db_session.status = SessionStatus.CAPTURING.value
        
        db.commit()
        db.refresh(db_session)
        
        # Log challenge issuance
        AuditLogService.log_event(
            db, 
            session_id, 
            "challenge_issued", 
            challenge
        )
        
        return db_session

    @staticmethod
    def record_verdicts(db: Session, session_id: str, verdicts: List[Dict[str, Any]]) -> None:
        """Save the individual specialist agent verdicts."""
        db_session = SessionManager.get_session(db, session_id)
        if not db_session:
            return
            
        db_session.status = SessionStatus.VERIFYING.value
        
        for v in verdicts:
            verdict_db = VerdictDB(
                session_id=session_id,
                agent_name=v["agent"],
                verdict=v["verdict"],
                confidence=v["confidence"],
                details=v.get("details", {}),
                processing_time_ms=v.get("processing_time_ms", 0.0)
            )
            db.add(verdict_db)
            
            # Log each agent's verdict
            AuditLogService.log_event(
                db, 
                session_id, 
                f"agent_verdict_{v['agent']}", 
                v
            )
            
        db.commit()

    @staticmethod
    def finalize_session(db: Session, session_id: str, decision: str, risk_score: float, explanation: str) -> SessionDB:
        """Record the final orchestrator decision and close the session."""
        db_session = SessionManager.get_session(db, session_id)
        if not db_session:
            return None
            
        db_session.status = SessionStatus.DECIDED.value
        db_session.decision = decision
        db_session.risk_score = risk_score
        db_session.explanation = explanation
        db_session.decided_at = datetime.utcnow()
        
        db.commit()
        db.refresh(db_session)
        
        # Log final decision
        AuditLogService.log_event(
            db, 
            session_id, 
            "final_decision", 
            {
                "decision": decision,
                "risk_score": risk_score,
                "explanation": explanation
            }
        )
        
        return db_session
