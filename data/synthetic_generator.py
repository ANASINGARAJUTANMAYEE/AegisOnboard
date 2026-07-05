"""
AegisOnboard Synthetic Data Generator
Generates mock onboarding sessions and test fixtures for the demo.
"""

import os
import json
import uuid
import random
from datetime import datetime, timedelta
import numpy as np
try:
    import cv2
    CV2_AVAILABLE = True
except ImportError:
    CV2_AVAILABLE = False
from PIL import Image

def generate_mock_session(risk_level: str) -> dict:
    """Generate a mock session payload."""
    names = ["Rahul Sharma", "Priya Patel", "Amit Singh", "Neha Gupta", "Vikram Reddy"]
    
    session = {
        "session_id": uuid.uuid4().hex,
        "applicant_name": random.choice(names),
        "timestamp": datetime.utcnow().isoformat(),
        "metadata": {
            "device": random.choice(["mobile", "desktop"]),
            "os": random.choice(["iOS", "Android", "Windows", "macOS"])
        }
    }
    
    # Generate mock device fingerprint
    if risk_level == "high":
        # Simulate camera injection attack
        session["fingerprint"] = {
            "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) OBS Virtual Camera",
            "canvas_hash": "a1b2c3d4",
            "webgl_hash": "e5f6g7h8",
            "platform": "Win32",
            "is_virtual_camera": True,
            "ip_address": "127.0.0.1"
        }
    else:
        # Normal user
        session["fingerprint"] = {
            "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "canvas_hash": uuid.uuid4().hex[:16],
            "webgl_hash": uuid.uuid4().hex[:16],
            "platform": "Win32",
            "is_virtual_camera": False,
            "ip_address": f"{random.randint(1, 255)}.{random.randint(1, 255)}.{random.randint(1, 255)}.{random.randint(1, 255)}"
        }
        
    return session

def generate_sample_images():
    """Create basic synthetic images for testing if real ones aren't available."""
    os.makedirs("data/sample_documents", exist_ok=True)
    os.makedirs("data/sample_videos", exist_ok=True)
    
    # Create a mock Aadhaar card
    if CV2_AVAILABLE:
        img = np.ones((400, 600, 3), dtype=np.uint8) * 240
        cv2.putText(img, "GOVERNMENT OF INDIA", (150, 50), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 0), 2)
        cv2.putText(img, "AADHAAR", (250, 100), cv2.FONT_HERSHEY_SIMPLEX, 1.5, (0, 0, 200), 3)
        cv2.putText(img, "1234 5678 9012", (180, 300), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 0, 0), 2)
        
        cv2.imwrite("data/sample_documents/mock_aadhaar_genuine.jpg", img)
        
        # Create a "forged" version
        img_forged = img.copy()
        cv2.putText(img_forged, "1234 5678 9012", (180, 300), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (50, 50, 50), 2) # Slightly different font/color
        # Add some noise to simulate tampering
        noise = np.random.randint(0, 50, (400, 600, 3), dtype=np.uint8)
        img_forged = cv2.addWeighted(img_forged, 0.8, noise, 0.2, 0)
        cv2.imwrite("data/sample_documents/mock_aadhaar_forged.jpg", img_forged)
        
    print("Generated sample fixtures in data/ directory.")

if __name__ == "__main__":
    generate_sample_images()
    
    sessions = [
        generate_mock_session("low"),
        generate_mock_session("low"),
        generate_mock_session("high")
    ]
    
    with open("data/mock_sessions.json", "w") as f:
        json.dump(sessions, f, indent=2)
        
    print(f"Generated {len(sessions)} mock sessions in data/mock_sessions.json")
