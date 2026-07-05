"""
AegisOnboard Risk Scorer
Calculates a unified, deterministic risk score from multiple agent verdicts.
"""

from typing import Dict, Any
from backend.config import config

def compute_risk_score(agent_reports: Dict[str, Any]) -> float:
    """
    Compute a weighted ensemble risk score based on agent confidence levels.
    
    Risk score range: 0.0 (Perfectly safe) to 1.0 (Definite fraud)
    
    Logic:
    - If an agent says "pass/real/clean" -> risk contribution = (1.0 - confidence) * weight
    - If an agent says "fail/synthetic/suspicious" -> risk contribution = confidence * weight
    """
    
    total_risk = 0.0
    weights = config.AGENT_WEIGHTS
    
    # Normalize weights just in case
    weight_sum = sum(weights.values())
    if weight_sum > 0:
        weights = {k: v / weight_sum for k, v in weights.items()}
    else:
        weights = {"liveness": 0.25, "deepfake": 0.25, "document": 0.25, "device": 0.25}

    for agent_name, report in agent_reports.items():
        weight = weights.get(agent_name, 0.0)
        verdict = report.get("verdict", "")
        confidence = report.get("confidence", 0.0)
        
        # Determine if the verdict is "positive" (genuine) or "negative" (fraudulent)
        positive_verdicts = ["pass", "real", "authentic", "clean"]
        negative_verdicts = ["fail", "synthetic", "forged", "suspicious"]
        
        if verdict in positive_verdicts:
            # High confidence it's real = low risk
            # E.g., confidence 0.9 -> risk contribution 0.1
            agent_risk = 1.0 - confidence
        elif verdict in negative_verdicts:
            # High confidence it's fake = high risk
            # E.g., confidence 0.9 -> risk contribution 0.9
            # Boost negative risk slightly to be safe
            agent_risk = min(1.0, confidence * 1.2)
        else:
            # Unknown verdict -> assume medium-high risk
            agent_risk = 0.6
            
        total_risk += agent_risk * weight

    # Apply non-linear scaling (logistic-like curve) to polarize scores
    # This pushes borderline scores toward the edges
    # formula: x^2 (if x<0.5) or 1-(1-x)^2 (if x>=0.5), softened
    
    if total_risk < 0.5:
        scaled_risk = total_risk * (0.5 + total_risk)
    else:
        scaled_risk = 1.0 - (1.0 - total_risk) * (1.5 - total_risk)

    return float(max(0.0, min(1.0, scaled_risk)))
