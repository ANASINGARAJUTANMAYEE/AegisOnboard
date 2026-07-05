"""
AegisOnboard Notification Service
Simulates sending downstream notifications (e.g., to Ops team or user email).
"""

from typing import Dict, Any

def send_notification(event_type: str, payload: Dict[str, Any]) -> None:
    """
    Mock notification service.
    In production, this would integrate with AWS SNS, SendGrid, Twilio, etc.
    """
    
    print("\n" + "="*50)
    print(f"🔔 NOTIFICATION EVENT: {event_type.upper()}")
    
    if event_type == "decision_reject":
        print(f"🚨 ALERT: High Risk Application Rejected!")
        print(f"Session ID: {payload.get('session_id')}")
        print(f"Risk Score: {payload.get('risk_score')}")
        print(f"Reason: {payload.get('explanation')}")
        print(f"Action: Route to Fraud Ops queue for manual review.")
        
    elif event_type == "decision_step_up":
        print(f"⚠️ NOTICE: Step-Up Verification Required.")
        print(f"Session ID: {payload.get('session_id')}")
        print(f"Action: Requesting user to complete secondary liveness challenge.")
        
    elif event_type == "decision_approve":
        print(f"✅ SUCCESS: Application Auto-Approved.")
        print(f"Session ID: {payload.get('session_id')}")
        print(f"Action: Trigger account creation webhook.")
        
    print("="*50 + "\n")
