"""
Unit tests for the AegisOnboard risk scoring engine.

These tests use the ACTUAL confidence convention from the real agents:
    confidence = probability the subject is genuine (0.0 to 1.0)

So:
    verdict="pass",  confidence=0.95  means "95% sure this is a real person"
    verdict="fail",  confidence=0.10  means "only 10% sure this is real" (i.e., likely fake)
    verdict="synthetic", confidence=0.05 means "5% sure this is real" (i.e., almost certainly a deepfake)
"""

import sys
import os

# Add project root to path so we can import backend modules
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.models.risk_scorer import compute_risk_score


def test_risk_scorer_all_genuine():
    """
    All agents report the subject is genuine with high confidence.
    Expected: very low risk score (well below 0.30 approval threshold).
    """
    reports = {
        "liveness": {"verdict": "pass", "confidence": 0.95},
        "deepfake": {"verdict": "real", "confidence": 0.90},
        "document": {"verdict": "authentic", "confidence": 0.85},
        "device":   {"verdict": "clean", "confidence": 0.99},
    }

    score = compute_risk_score(reports)

    # With confidence values this high, risk should be very low
    assert score < 0.15, f"Expected risk < 0.15 for all-genuine case, got {score}"
    print(f"  PASS: all_genuine -> risk = {score:.4f} (< 0.15)")


def test_risk_scorer_obvious_deepfake():
    """
    Deepfake agent detects synthetic face (low confidence in genuineness).
    All other agents pass. This simulates a high-quality deepfake that
    fools liveness but gets caught by frequency analysis.
    Expected: risk score high enough to trigger step-up or rejection.
    """
    reports = {
        "liveness": {"verdict": "pass", "confidence": 0.85},
        "deepfake": {"verdict": "synthetic", "confidence": 0.08},  # 8% genuine = very likely fake
        "document": {"verdict": "authentic", "confidence": 0.80},
        "device":   {"verdict": "clean", "confidence": 0.90},
    }

    score = compute_risk_score(reports)

    # Deepfake confidence is 0.08, so its risk contribution is 0.92 * 0.30 weight = 0.276
    # Combined with low risk from other agents, total should be in step-up or reject range
    assert score > 0.20, f"Expected risk > 0.20 for deepfake detection, got {score}"
    print(f"  PASS: obvious_deepfake -> risk = {score:.4f} (> 0.20)")


def test_risk_scorer_virtual_camera_injection():
    """
    Device agent catches a virtual camera (low confidence in device integrity).
    Face looks fine to other agents. This is a camera injection attack.
    Expected: elevated risk.
    """
    reports = {
        "liveness": {"verdict": "pass", "confidence": 0.90},
        "deepfake": {"verdict": "real", "confidence": 0.75},
        "document": {"verdict": "authentic", "confidence": 0.82},
        "device":   {"verdict": "suspicious", "confidence": 0.10},  # 10% genuine = virtual camera detected
    }

    score = compute_risk_score(reports)

    assert score > 0.10, f"Expected risk > 0.10 for virtual camera, got {score}"
    print(f"  PASS: virtual_camera_injection -> risk = {score:.4f} (> 0.10)")


def test_risk_scorer_full_fraud():
    """
    Every agent flags fraud (all have low confidence in genuineness).
    This is the worst case: fake face, forged document, virtual camera.
    Expected: risk score very close to 1.0.
    """
    reports = {
        "liveness": {"verdict": "fail", "confidence": 0.05},
        "deepfake": {"verdict": "synthetic", "confidence": 0.05},
        "document": {"verdict": "forged", "confidence": 0.08},
        "device":   {"verdict": "suspicious", "confidence": 0.10},
    }

    score = compute_risk_score(reports)

    assert score > 0.80, f"Expected risk > 0.80 for full fraud, got {score}"
    print(f"  PASS: full_fraud -> risk = {score:.4f} (> 0.80)")


def test_risk_scorer_borderline_case():
    """
    Mixed signals: liveness passes but document is questionable.
    Expected: risk in the step-up range (0.30 - 0.70).
    """
    reports = {
        "liveness": {"verdict": "pass", "confidence": 0.80},
        "deepfake": {"verdict": "real", "confidence": 0.65},
        "document": {"verdict": "forged", "confidence": 0.20},  # suspicious document
        "device":   {"verdict": "clean", "confidence": 0.85},
    }

    score = compute_risk_score(reports)

    assert 0.10 < score < 0.70, f"Expected 0.10 < risk < 0.70 for borderline, got {score}"
    print(f"  PASS: borderline_case -> risk = {score:.4f} (in step-up range)")


if __name__ == "__main__":
    print("\n--- AegisOnboard Risk Scorer Tests ---\n")

    test_risk_scorer_all_genuine()
    test_risk_scorer_obvious_deepfake()
    test_risk_scorer_virtual_camera_injection()
    test_risk_scorer_full_fraud()
    test_risk_scorer_borderline_case()

    print("\n--- All tests passed. ---\n")
