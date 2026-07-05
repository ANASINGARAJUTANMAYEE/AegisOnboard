"""
AegisOnboard Audit Log Service
Manages the tamper-evident hash chain for all session events.
"""

from typing import Dict, Any, List
from sqlalchemy.orm import Session
from backend.db.models_db import AuditLogDB
from backend.utils.crypto_utils import hash_event, generate_genesis_hash

class AuditLogService:
    """
    Service for writing and reading tamper-evident audit logs.
    """

    @staticmethod
    def log_event(db: Session, session_id: str, event_type: str, event_data: Dict[str, Any]) -> AuditLogDB:
        """
        Record a new event in the session's audit chain.
        """
        # Get the last event to continue the chain
        last_event = db.query(AuditLogDB).filter(
            AuditLogDB.session_id == session_id
        ).order_by(AuditLogDB.event_index.desc()).first()

        if last_event:
            previous_hash = last_event.current_hash
            event_index = last_event.event_index + 1
        else:
            previous_hash = generate_genesis_hash()
            event_index = 0

        # Compute new hash
        current_hash = hash_event(previous_hash, event_data)

        # Create DB record
        audit_entry = AuditLogDB(
            session_id=session_id,
            event_index=event_index,
            event_type=event_type,
            event_data=event_data,
            previous_hash=previous_hash,
            current_hash=current_hash
        )
        
        db.add(audit_entry)
        db.commit()
        db.refresh(audit_entry)
        
        return audit_entry

    @staticmethod
    def get_chain(db: Session, session_id: str) -> List[AuditLogDB]:
        """
        Retrieve the full audit chain for a session.
        """
        return db.query(AuditLogDB).filter(
            AuditLogDB.session_id == session_id
        ).order_by(AuditLogDB.event_index.asc()).all()

    @staticmethod
    def verify_chain(db: Session, session_id: str) -> bool:
        """
        Verify the mathematical integrity of the session's audit chain.
        """
        chain = AuditLogService.get_chain(db, session_id)
        if not chain:
            return True

        for i, entry in enumerate(chain):
            # Check genesis hash for the first event
            if i == 0:
                if entry.previous_hash != generate_genesis_hash():
                    return False
            else:
                # Ensure hash continuity
                if entry.previous_hash != chain[i-1].current_hash:
                    return False

            # Verify the current hash is actually derived from the data
            expected_hash = hash_event(entry.previous_hash, entry.event_data)
            if entry.current_hash != expected_hash:
                return False

        return True
