"""
AegisOnboard Risk Scorer
Calculates a unified, deterministic risk score from multiple agent verdicts.

Convention used across ALL agents:
    - confidence = probability that the subject is GENUINE (0.0 to 1.0)
    - High confidence + positive verdict ("pass", "real", "clean", "authentic") = safe
    - Low confidence + negative verdict ("fail", "synthetic", "suspicious", "forged") = fraud
"""

from typing import Dict, Any
from backend.config import config


def compute_risk_score(agent_reports: Dict[str, Any]) -> float:
    """
    Compute a weighted ensemble risk score based on agent confidence levels.

    Risk score range: 0.0 (perfectly safe) to 1.0 (definite fraud)

    Logic:
        For ANY verdict, risk contribution = (1.0 - confidence) * weight
        Because confidence always means "probability genuine":
          - confidence 0.95 on "pass"  -> risk = 0.05 (low, correct)
          - confidence 0.10 on "fail"  -> risk = 0.90 (high, correct)
          - confidence 0.10 on "synthetic" -> risk = 0.90 (high, correct)

    This unified formula works regardless of verdict label, because
    every agent already encodes its belief about genuineness into the
    confidence value itself.
    """

    total_risk = 0.0
    weights = config.AGENT_WEIGHTS.copy()

    # Normalize weights so they sum to 1.0
    weight_sum = sum(weights.values())
    if weight_sum > 0:
        weights = {k: v / weight_sum for k, v in weights.items()}
    else:
        weights = {
            "liveness": 0.25,
            "deepfake": 0.25,
            "document": 0.25,
            "device": 0.25,
        }

    for agent_name, report in agent_reports.items():
        weight = weights.get(agent_name, 0.0)
        confidence = report.get("confidence", 0.5)

        # Risk is simply the inverse of confidence in genuineness.
        # This is correct for BOTH positive and negative verdicts because
        # all agents use the same convention: confidence = P(genuine).
        agent_risk = 1.0 - confidence

        # Clamp to valid range
        agent_risk = max(0.0, min(1.0, agent_risk))

        total_risk += agent_risk * weight

    # Apply non-linear scaling to polarize borderline scores.
    # Scores near 0 stay near 0, scores near 1 stay near 1,
    # but the middle range gets pushed toward the edges.
    if total_risk < 0.5:
        scaled_risk = total_risk * (0.5 + total_risk)
    else:
        scaled_risk = 1.0 - (1.0 - total_risk) * (1.5 - total_risk)

    return float(max(0.0, min(1.0, scaled_risk)))
