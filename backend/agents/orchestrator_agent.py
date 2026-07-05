"""
AegisOnboard Orchestrator Agent
Aggregates verdicts from all specialist agents and uses LLM reasoning
(or weighted fallback) to make a final risk-adaptive decision.
"""

import json
import time
from typing import Dict, Any, List

try:
    import google.generativeai as genai
    GEMINI_AVAILABLE = True
except ImportError:
    GEMINI_AVAILABLE = False

from backend.config import config
from backend.models.risk_scorer import compute_risk_score


class OrchestratorAgent:
    """
    The "Brain" of the AegisOnboard multi-agent system.

    Instead of relying on a single static threshold, this agent takes the structured
    verdicts from all 4 specialist agents and uses an LLM to reason over the combined
    evidence, mimicking a human fraud analyst's decision process.

    If the LLM is unavailable (or for speed), it falls back to a calibrated
    weighted risk score.
    """

    def __init__(self):
        self.llm_enabled = GEMINI_AVAILABLE and bool(config.GEMINI_API_KEY)

        if self.llm_enabled:
            genai.configure(api_key=config.GEMINI_API_KEY)
            self.model = genai.GenerativeModel('gemini-1.5-flash')
            
            # System prompt for the orchestrator
            self.system_prompt = """
            You are AegisOnboard, an expert AI fraud analyst for a bank's autonomous onboarding system.
            You will receive diagnostic reports from 4 specialist agents:
            1. Liveness (detects if face is live/moving)
            2. Deepfake (detects AI-generated faces/injected video)
            3. Document (detects forged IDs)
            4. Device (detects virtual cameras/automation)

            Your task is to analyze the combined evidence and make a FINAL DECISION.
            
            DECISION RULES:
            - If ANY agent detects critical fraud (e.g., virtual camera, clear deepfake), outcome must be REJECT.
            - If confidence is high across all agents (>0.7) and verdicts are clean, outcome must be APPROVE.
            - If there is mixed signals, moderate confidence, or minor anomalies, outcome must be STEP_UP (ask user for another challenge).

            Respond ONLY with a valid JSON object matching this schema:
            {
                "decision": "approve" | "step_up" | "reject",
                "explanation": "A concise, 1-2 sentence plain English explanation of your reasoning"
            }
            """

    async def _call_llm_reasoning(self, agent_reports: Dict[str, Any], risk_score: float) -> Dict[str, str]:
        """Call Gemini API for reasoned decision making."""
        if not self.llm_enabled:
            return self._fallback_decision(risk_score, agent_reports)

        try:
            prompt = f"{self.system_prompt}\n\nREPORTS:\n{json.dumps(agent_reports, indent=2)}\n\nCalculated Risk Score: {risk_score}\n\nJSON Response:"
            
            response = self.model.generate_content(prompt)
            
            # Extract JSON from response
            text = response.text.strip()
            if text.startswith("```json"):
                text = text[7:-3]
            elif text.startswith("```"):
                text = text[3:-3]
                
            result = json.loads(text.strip())
            
            # Validate output
            if result.get("decision") not in ["approve", "step_up", "reject"]:
                return self._fallback_decision(risk_score, agent_reports)
                
            return result
            
        except Exception as e:
            print(f"LLM Reasoning failed: {str(e)}")
            return self._fallback_decision(risk_score, agent_reports)

    def _fallback_decision(self, risk_score: float, agent_reports: Dict[str, Any]) -> Dict[str, str]:
        """Fallback deterministic logic if LLM is disabled or fails."""
        
        # Hard fail conditions (overrides risk score)
        device_report = agent_reports.get("device", {})
        if device_report.get("verdict") == "suspicious" and device_report.get("details", {}).get("virtual_camera", {}).get("virtual_camera_detected"):
            return {
                "decision": "reject",
                "explanation": "Virtual camera driver detected. High risk of camera injection attack."
            }
            
        liveness_report = agent_reports.get("liveness", {})
        if liveness_report.get("verdict") == "fail" and liveness_report.get("confidence", 1.0) < 0.2:
            return {
                "decision": "reject",
                "explanation": "Failed liveness challenge completely. Probable static image."
            }

        # Threshold-based decision
        if risk_score <= config.APPROVE_THRESHOLD:
            decision = "approve"
            explanation = "All specialist agents report high confidence. No significant fraud indicators detected."
        elif risk_score >= config.REJECT_THRESHOLD:
            decision = "reject"
            explanation = f"High risk score ({risk_score:.2f}) indicates probable fraud. Multiple anomalies detected."
        else:
            decision = "step_up"
            explanation = "Moderate risk detected. Step-up verification required to establish trust."

        return {
            "decision": decision,
            "explanation": explanation
        }

    async def decide(self, agent_verdicts: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Main entry point for Orchestrator.
        Takes a list of agent verdicts, computes risk, and makes a final decision.
        """
        start_time = time.time()
        
        # Organize reports by agent name
        reports = {v["agent"]: v for v in agent_verdicts}
        
        # 1. Compute deterministic risk score (0.0 to 1.0, higher = more risk)
        risk_score = compute_risk_score(reports)
        
        # 2. Get LLM reasoning
        llm_result = await self._call_llm_reasoning(reports, risk_score)
        
        processing_time = round((time.time() - start_time) * 1000, 2)
        
        return {
            "risk_score": round(risk_score, 3),
            "decision": llm_result["decision"],
            "explanation": llm_result["explanation"],
            "used_llm": self.llm_enabled,
            "processing_time_ms": processing_time
        }
