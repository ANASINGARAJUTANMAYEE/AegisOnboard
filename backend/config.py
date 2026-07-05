"""
AegisOnboard Configuration Module
Loads environment variables and defines all tunable parameters.
"""

import os
from dotenv import load_dotenv
from pathlib import Path

# Load .env file
env_path = Path(__file__).parent.parent / ".env"
load_dotenv(dotenv_path=env_path)


class Config:
    """Central configuration for AegisOnboard."""

    # --- LLM API ---
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")

    # --- Risk Thresholds ---
    # Sessions with risk score below this are auto-approved
    APPROVE_THRESHOLD: float = float(os.getenv("APPROVE_THRESHOLD", "0.3"))
    # Sessions with risk score above this are rejected; between approve and reject = step-up
    REJECT_THRESHOLD: float = float(os.getenv("REJECT_THRESHOLD", "0.7"))

    # Maximum number of step-up challenges before auto-rejecting
    MAX_STEPUP_ATTEMPTS: int = int(os.getenv("MAX_STEPUP_ATTEMPTS", "2"))

    # --- Agent Weights (for weighted ensemble scoring) ---
    AGENT_WEIGHTS: dict = {
        "liveness": float(os.getenv("LIVENESS_WEIGHT", "0.30")),
        "deepfake": float(os.getenv("DEEPFAKE_WEIGHT", "0.30")),
        "document": float(os.getenv("DOCUMENT_WEIGHT", "0.25")),
        "device": float(os.getenv("DEVICE_WEIGHT", "0.15")),
    }

    # --- Database ---
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./aegisonboard.db")

    # --- Session ---
    SESSION_TIMEOUT_SECONDS: int = int(os.getenv("SESSION_TIMEOUT_SECONDS", "300"))

    # --- Server ---
    HOST: str = os.getenv("HOST", "0.0.0.0")
    PORT: int = int(os.getenv("PORT", "8000"))
    DEBUG: bool = os.getenv("DEBUG", "true").lower() == "true"

    # --- Liveness Challenge Config ---
    CHALLENGE_TYPES: list = [
        "turn_head_left",
        "turn_head_right",
        "blink_twice",
        "nod_head",
        "read_number",
        "look_up",
        "smile",
    ]
    CHALLENGE_TIMEOUT_SECONDS: int = 15

    # --- Deepfake Detection ---
    FFT_ARTIFACT_THRESHOLD: float = 0.45
    FRAME_CONSISTENCY_THRESHOLD: float = 0.85

    # --- Document Forensics ---
    MIN_OCR_CONFIDENCE: float = 0.6
    SUPPORTED_DOC_TYPES: list = ["aadhaar", "pan", "passport", "driving_license"]

    # --- Audit Log ---
    AUDIT_LOG_PATH: str = os.getenv("AUDIT_LOG_PATH", "./audit_logs/")


config = Config()
