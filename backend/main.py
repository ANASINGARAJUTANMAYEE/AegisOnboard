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
    allow_origins=["*"], # In production, restrict to frontend domain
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
    db_session = SessionManager.create_session(db, applicant_name=req.applicant_name, metadata=req.metadata)
    
    # 2. Generate random liveness challenge
    challenge_data = liveness_agent.generate_challenge()
    
    # 3. Update session with challenge
    SessionManager.update_challenge(db, db_session.id, challenge_data)
    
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
    Runs all 4 specialist agents in parallel, aggregates verdicts, and makes a final decision.
    """
    total_start_time = time.time()
    
    # 1. Validate session
    db_session = SessionManager.get_session(db, req.session_id)
    if not db_session:
        raise HTTPException(status_code=404, detail="Session not found")
        
    if db_session.status == schemas.SessionStatus.DECIDED:
        raise HTTPException(status_code=400, detail="Session already decided")

    # Reconstruct challenge from DB state
    current_challenge = {
        "type": db_session.current_challenge_type,
        "instruction": db_session.current_challenge_instruction,
        "value": db_session.current_challenge_value
    }

    # 2. Run specialist agents concurrently using asyncio
    # In a real microservice architecture, these would be separate services/queues
    
    tasks = [
        liveness_agent.analyze(req.video_frames_base64, current_challenge, req.challenge_response),
        deepfake_agent.analyze(req.video_frames_base64),
        document_agent.analyze(req.document_image_base64, req.document_type),
        device_agent.analyze(req.device_fingerprint)
    ]
    
    # Gather results
    agent_verdicts = await asyncio.gather(*tasks)
    
    # 3. Record agent verdicts to DB and Audit Log
    SessionManager.record_verdicts(db, db_session.id, agent_verdicts)
    
    # 4. Orchestrator decides final outcome based on all verdicts
    decision_result = await orchestrator.decide(agent_verdicts)
    
    # 5. Finalize session
    db_session = SessionManager.finalize_session(
        db, 
        db_session.id, 
        decision_result["decision"], 
        decision_result["risk_score"], 
        decision_result["explanation"]
    )
    
    # 6. Prepare response (and optionally generate step-up challenge)
    response_data = {
        "session_id": db_session.id,
        "status": db_session.status,
        "agent_verdicts": agent_verdicts,
        "risk_score": decision_result["risk_score"],
        "decision": decision_result["decision"],
        "explanation": decision_result["explanation"],
        "processing_time_ms": round((time.time() - total_start_time) * 1000, 2)
    }
    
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
    response_data["audit_hash"] = audit_chain[-1].current_hash if audit_chain else "0"*64
    
    # Simulate notification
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
