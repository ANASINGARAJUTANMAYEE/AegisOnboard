import pytest
from backend.models.risk_scorer import compute_risk_score

def test_risk_scorer_all_pass():
    """Test risk score when all agents report genuine signals."""
    reports = {
        "liveness": {"verdict": "pass", "confidence": 0.95},
        "deepfake": {"verdict": "real", "confidence": 0.90},
        "document": {"verdict": "authentic", "confidence": 0.85},
        "device": {"verdict": "clean", "confidence": 0.99}
    }
    
    score = compute_risk_score(reports)
    # Risk should be very low (close to 0.0)
    assert score < 0.15

def test_risk_scorer_single_high_risk():
    """Test risk score when one critical agent flags fraud."""
    reports = {
        "liveness": {"verdict": "pass", "confidence": 0.95},
        "deepfake": {"verdict": "real", "confidence": 0.90},
        "document": {"verdict": "authentic", "confidence": 0.85},
        # Device agent caught a virtual camera
        "device": {"verdict": "suspicious", "confidence": 0.99} 
    }
    
    score = compute_risk_score(reports)
    # The non-linear scaling should push this to a higher risk band
    assert score > 0.4

def test_risk_scorer_all_fail():
    """Test risk score when all agents flag fraud."""
    reports = {
        "liveness": {"verdict": "fail", "confidence": 0.85},
        "deepfake": {"verdict": "synthetic", "confidence": 0.92},
        "document": {"verdict": "forged", "confidence": 0.88},
        "device": {"verdict": "suspicious", "confidence": 0.95}
    }
    
    score = compute_risk_score(reports)
    # Risk should be very high (close to 1.0)
    assert score > 0.85
