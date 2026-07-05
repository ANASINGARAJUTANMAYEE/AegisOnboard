"""
AegisOnboard Main API
FastAPI entrypoint and route definitions.
"""

import time
import asyncio
from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from backend.db.database import engine, Base, get_db
from backend.config import config
from backend.models import schemas
from backend.services.session_manager import SessionManager
from backend.services.audit_log import AuditLogService
from backend.services.notification import send_notification

# Import Agents
from backend.agents.liveness_agent import LivenessAgent
from backend.agents.deepfake_agent import DeepfakeAgent
from backend.agents.document_agent import DocumentAgent
from backend.agents.device_agent import DeviceAgent
from backend.agents.orchestrator_agent import OrchestratorAgent

# Initialize DB tables
Base.metadata.create_all(bind=engine)

# Initialize FastAPI App
app = FastAPI(
    title="AegisOnboard API",
    description="Agentic Fraud-Resilience Layer for Autonomous Customer Onboarding",
    version="1.0.0"
)

# Enable CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, restrict to frontend domain
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize singleton agents
liveness_agent = LivenessAgent()
deepfake_agent = DeepfakeAgent()
document_agent = DocumentAgent()
device_agent = DeviceAgent()
orchestrator = OrchestratorAgent()

# In-memory step-up attempt tracker (per session)
# In production this would be stored in the database
stepup_attempts: dict = {}


@app.get("/health", response_model=schemas.HealthResponse)
def health_check():
    return schemas.HealthResponse(
        status="healthy",
        agents_available=["liveness", "deepfake", "document", "device", "orchestrator"]
    )


@app.post("/session/start", response_model=schemas.SessionStartResponse)
def start_session(req: schemas.SessionStartRequest, db: Session = Depends(get_db)):
    """Initialize a new onboarding session and generate the first dynamic challenge."""

    # 1. Create session in DB
    db_session = SessionManager.create_session(
        db, applicant_name=req.applicant_name, metadata=req.metadata
    )

    # 2. Generate random liveness challenge
    challenge_data = liveness_agent.generate_challenge()

    # 3. Update session with challenge
    SessionManager.update_challenge(db, db_session.id, challenge_data)

    # 4. Initialize step-up counter for this session
    stepup_attempts[db_session.id] = 0

    return {
        "session_id": db_session.id,
        "status": db_session.status,
        "challenge": {
            "challenge_type": challenge_data["type"],
            "challenge_instruction": challenge_data["instruction"],
            "challenge_value": challenge_data.get("value"),
            "expires_at": challenge_data["expires_at"]
        }
    }


@app.post("/session/verify", response_model=schemas.VerificationResponse)
async def verify_session(req: schemas.VerificationRequest, db: Session = Depends(get_db)):
    """
    Core verification endpoint.
    Runs all 4 specialist agents in parallel using asyncio.to_thread()
    for true concurrency, aggregates verdicts, and makes a final decision.
    """
    total_start_time = time.time()

    # 1. Validate session exists
    db_session = SessionManager.get_session(db, req.session_id)
    if not db_session:
        raise HTTPException(status_code=404, detail="Session not found")

    if db_session.status == schemas.SessionStatus.DECIDED.value:
        raise HTTPException(status_code=400, detail="Session already decided")

    # Reconstruct challenge from DB state
    current_challenge = {
        "type": db_session.current_challenge_type,
        "instruction": db_session.current_challenge_instruction,
        "value": db_session.current_challenge_value
    }

    # 2. Run all 4 specialist agents in TRUE parallel using asyncio.to_thread()
    #    Each agent's analyze() method contains CPU-bound work (image processing,
    #    FFT computation). Wrapping in to_thread() lets asyncio.gather() run them
    #    on separate threads simultaneously, rather than sequentially on the event loop.
    agent_verdicts = await asyncio.gather(
        asyncio.to_thread(
            asyncio.run,
            liveness_agent.analyze(req.video_frames_base64, current_challenge, req.challenge_response)
        ),
        asyncio.to_thread(
            asyncio.run,
            deepfake_agent.analyze(req.video_frames_base64)
        ),
        asyncio.to_thread(
            asyncio.run,
            document_agent.analyze(req.document_image_base64, req.document_type)
        ),
        asyncio.to_thread(
            asyncio.run,
            device_agent.analyze(req.device_fingerprint)
        ),
    )

    # 3. Record agent verdicts to DB and Audit Log
    SessionManager.record_verdicts(db, db_session.id, agent_verdicts)

    # 4. Orchestrator decides final outcome based on all verdicts
    decision_result = await orchestrator.decide(agent_verdicts)

    # 5. Handle decision with proper step-up lifecycle
    #    IMPORTANT: Only finalize the session on approve or reject.
    #    Step-up is an intermediate state, not a final decision.

    current_attempts = stepup_attempts.get(db_session.id, 0)

    if decision_result["decision"] == "step_up":
        # Check if max step-up attempts have been exceeded
        if current_attempts >= config.MAX_STEPUP_ATTEMPTS:
            # Too many step-ups — force reject
            decision_result["decision"] = "reject"
            decision_result["explanation"] = (
                f"Maximum step-up attempts ({config.MAX_STEPUP_ATTEMPTS}) exhausted. "
                "Unable to establish sufficient trust through repeated challenges. "
                "Routing to manual review."
            )
            # Now finalize as rejected
            db_session = SessionManager.finalize_session(
                db,
                db_session.id,
                decision_result["decision"],
                decision_result["risk_score"],
                decision_result["explanation"]
            )
        else:
            # Increment step-up counter
            stepup_attempts[db_session.id] = current_attempts + 1

            # Log the step-up event to audit trail (but do NOT finalize session)
            AuditLogService.log_event(
                db,
                db_session.id,
                "step_up_requested",
                {
                    "attempt": current_attempts + 1,
                    "max_attempts": config.MAX_STEPUP_ATTEMPTS,
                    "risk_score": decision_result["risk_score"],
                    "explanation": decision_result["explanation"]
                }
            )

            # Generate a new challenge and keep session in CAPTURING state
            new_challenge = liveness_agent.generate_challenge()
            SessionManager.update_challenge(db, db_session.id, new_challenge)
    else:
        # approve or reject — finalize the session
        db_session = SessionManager.finalize_session(
            db,
            db_session.id,
            decision_result["decision"],
            decision_result["risk_score"],
            decision_result["explanation"]
        )
        # Clean up step-up counter
        stepup_attempts.pop(db_session.id, None)

    # 6. Build response
    response_data = {
        "session_id": db_session.id,
        "status": db_session.status,
        "agent_verdicts": agent_verdicts,
        "risk_score": decision_result["risk_score"],
        "decision": decision_result["decision"],
        "explanation": decision_result["explanation"],
        "processing_time_ms": round((time.time() - total_start_time) * 1000, 2)
    }

    # If step-up, include the new challenge in the response
    if decision_result["decision"] == "step_up":
        new_challenge = liveness_agent.generate_challenge()
        SessionManager.update_challenge(db, db_session.id, new_challenge)
        response_data["step_up_challenge"] = {
            "challenge_type": new_challenge["type"],
            "challenge_instruction": new_challenge["instruction"],
            "challenge_value": new_challenge.get("value"),
            "expires_at": new_challenge["expires_at"]
        }

    # Get latest audit hash to prove tamper-evidence
    audit_chain = AuditLogService.get_chain(db, db_session.id)
    response_data["audit_hash"] = audit_chain[-1].current_hash if audit_chain else "0" * 64

    # Send downstream notification
    send_notification(f"decision_{decision_result['decision']}", response_data)

    return response_data


@app.get("/session/{session_id}/audit", response_model=schemas.AuditChainResponse)
def get_audit_trail(session_id: str, db: Session = Depends(get_db)):
    """Retrieve and verify the hash-chained audit log for a session."""

    db_session = SessionManager.get_session(db, session_id)
    if not db_session:
        raise HTTPException(status_code=404, detail="Session not found")

    chain_valid = AuditLogService.verify_chain(db, session_id)
    chain = AuditLogService.get_chain(db, session_id)

    return {
        "session_id": session_id,
        "chain_length": len(chain),
        "chain_valid": chain_valid,
        "entries": [
            {
                "event_index": e.event_index,
                "event_type": e.event_type,
                "event_data": e.event_data,
                "timestamp": e.timestamp,
                "current_hash": e.current_hash,
                "previous_hash": e.previous_hash
            } for e in chain
        ]
    }
