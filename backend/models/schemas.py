"""
AegisOnboard Pydantic Schemas
Defines all request/response models for the API.
"""

from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from enum import Enum
from datetime import datetime


# --- Enums ---

class SessionStatus(str, Enum):
    STARTED = "started"
    CAPTURING = "capturing"
    VERIFYING = "verifying"
    DECIDED = "decided"
    EXPIRED = "expired"


class Decision(str, Enum):
    APPROVE = "approve"
    STEPUP = "step_up"
    REJECT = "reject"


class AgentName(str, Enum):
    LIVENESS = "liveness"
    DEEPFAKE = "deepfake"
    DOCUMENT = "document"
    DEVICE = "device"


class Verdict(str, Enum):
    PASS = "pass"
    FAIL = "fail"
    REAL = "real"
    SYNTHETIC = "synthetic"
    AUTHENTIC = "authentic"
    FORGED = "forged"
    CLEAN = "clean"
    SUSPICIOUS = "suspicious"


# --- Request Models ---

class SessionStartRequest(BaseModel):
    applicant_name: Optional[str] = Field(None, description="Applicant's name (optional for demo)")
    applicant_email: Optional[str] = Field(None, description="Applicant's email (optional for demo)")
    metadata: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Additional metadata")


class DeviceFingerprintData(BaseModel):
    user_agent: str = Field(..., description="Browser user agent string")
    canvas_hash: Optional[str] = Field(None, description="Canvas fingerprint hash")
    webgl_hash: Optional[str] = Field(None, description="WebGL fingerprint hash")
    screen_resolution: Optional[str] = Field(None, description="Screen resolution")
    timezone: Optional[str] = Field(None, description="Browser timezone")
    platform: Optional[str] = Field(None, description="OS platform")
    is_virtual_camera: Optional[bool] = Field(None, description="Virtual camera detected by client")
    ip_address: Optional[str] = Field(None, description="Client IP address")


class VerificationRequest(BaseModel):
    session_id: str = Field(..., description="Active session ID")
    video_frames_base64: Optional[List[str]] = Field(None, description="Base64-encoded video frames")
    document_image_base64: Optional[str] = Field(None, description="Base64-encoded document image")
    document_type: Optional[str] = Field(None, description="Type of document (aadhaar, pan, etc.)")
    device_fingerprint: Optional[DeviceFingerprintData] = None
    challenge_response: Optional[Dict[str, Any]] = Field(None, description="Response to liveness challenge")


# --- Response Models ---

class AgentVerdict(BaseModel):
    agent: AgentName
    verdict: str
    confidence: float = Field(..., ge=0.0, le=1.0)
    details: Optional[Dict[str, Any]] = Field(default_factory=dict)
    processing_time_ms: Optional[float] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class ChallengeData(BaseModel):
    challenge_type: str
    challenge_instruction: str
    challenge_value: Optional[str] = Field(None, description="E.g., the number to read aloud")
    expires_at: datetime


class SessionStartResponse(BaseModel):
    session_id: str
    status: SessionStatus
    challenge: ChallengeData
    message: str = "Session started. Please complete the liveness challenge."


class VerificationResponse(BaseModel):
    session_id: str
    status: SessionStatus
    agent_verdicts: List[AgentVerdict]
    risk_score: float = Field(..., ge=0.0, le=1.0)
    decision: Decision
    explanation: str
    step_up_challenge: Optional[ChallengeData] = None
    audit_hash: str
    processing_time_ms: float


class SessionHistoryResponse(BaseModel):
    session_id: str
    status: SessionStatus
    created_at: datetime
    decided_at: Optional[datetime] = None
    decision: Optional[Decision] = None
    risk_score: Optional[float] = None
    agent_verdicts: Optional[List[AgentVerdict]] = None
    explanation: Optional[str] = None


class AuditLogEntry(BaseModel):
    event_index: int
    event_type: str
    event_data: Dict[str, Any]
    timestamp: datetime
    current_hash: str
    previous_hash: str


class AuditChainResponse(BaseModel):
    session_id: str
    chain_length: int
    chain_valid: bool
    entries: List[AuditLogEntry]


class HealthResponse(BaseModel):
    status: str = "healthy"
    version: str = "1.0.0"
    agents_available: List[str]
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class DashboardStats(BaseModel):
    total_sessions: int
    approved: int
    rejected: int
    step_ups: int
    avg_risk_score: float
    fraud_detection_rate: float
    avg_processing_time_ms: float
