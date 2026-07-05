"""
AegisOnboard Device Integrity Agent
Analyzes browser/device fingerprint and detects camera injection attacks.
"""

import time
import hashlib
import re
from typing import Dict, Any, Optional, List


# Known virtual camera driver signatures
VIRTUAL_CAMERA_SIGNATURES = [
    "obs virtual camera",
    "obs-camera",
    "manycam",
    "snap camera",
    "snapcamera",
    "xsplit vcam",
    "xsplit broadcaster",
    "droidcam",
    "iriun webcam",
    "epoccam",
    "newtek ndi",
    "chromacam",
    "sparkocam",
    "youcam",
    "virtual cam",
    "v4l2loopback",  # Linux virtual camera
    "akvcam",
    "fake",
    "dummy",
    "screen capture",
]

# Suspicious user agent patterns
SUSPICIOUS_UA_PATTERNS = [
    r"headless",
    r"phantom",
    r"selenium",
    r"puppeteer",
    r"playwright",
    r"cypress",
    r"webdriver",
    r"bot",
    r"crawl",
    r"spider",
]

# Known automation/testing browser indicators
AUTOMATION_INDICATORS = [
    "webdriver",
    "navigator.webdriver",
    "__selenium",
    "__webdriver",
    "_phantom",
    "callPhantom",
    "domAutomation",
]


class DeviceAgent:
    """
    Specialist agent for device and browser integrity verification.

    Detection methods:
    1. Virtual camera detection (known driver signatures)
    2. Browser fingerprint analysis (canvas/WebGL hash consistency)
    3. Automation/bot detection (headless browser indicators)
    4. IP/geo sanity checks
    5. Device consistency scoring
    """

    def __init__(self):
        pass

    def _check_virtual_camera(self, fingerprint: Dict[str, Any]) -> Dict[str, Any]:
        """
        Check for virtual camera drivers that could be used
        for camera injection attacks (playing pre-recorded video).

        We check THREE sources for virtual camera evidence:
        1. camera_labels: Device labels from navigator.mediaDevices.enumerateDevices()
           This is the CORRECT place to find camera names like "OBS Virtual Camera".
        2. user_agent: Rarely contains camera info, but some injection tools modify it.
        3. is_virtual_camera: Client-side boolean flag from JavaScript detection.
        """
        user_agent = fingerprint.get("user_agent", "").lower()
        is_virtual = fingerprint.get("is_virtual_camera", None)
        camera_labels = fingerprint.get("camera_labels", [])  # From enumerateDevices()

        detected_signatures = []

        # Primary check: scan camera device labels from enumerateDevices()
        # This is where virtual camera names actually appear (not in user_agent)
        for label in camera_labels:
            label_lower = label.lower()
            for sig in VIRTUAL_CAMERA_SIGNATURES:
                if sig in label_lower:
                    detected_signatures.append(f"camera_label:{sig}")

        # Secondary check: scan user_agent as a fallback
        for sig in VIRTUAL_CAMERA_SIGNATURES:
            if sig in user_agent:
                detected_signatures.append(f"user_agent:{sig}")

        # Tertiary: client-side JavaScript detection
        client_detected = is_virtual is True

        # Combined result: any positive signal is suspicious
        is_suspicious = len(detected_signatures) > 0 or client_detected

        return {
            "virtual_camera_detected": is_suspicious,
            "detected_signatures": detected_signatures,
            "client_side_detection": client_detected,
            "camera_labels_checked": len(camera_labels),
            "risk_level": "high" if is_suspicious else "low",
        }

    def _analyze_browser_fingerprint(self, fingerprint: Dict[str, Any]) -> Dict[str, Any]:
        """
        Analyze browser fingerprint for consistency and anomalies.

        Legitimate browsers produce consistent fingerprints.
        Spoofed or automated browsers may have inconsistencies.
        """
        user_agent = fingerprint.get("user_agent", "")
        canvas_hash = fingerprint.get("canvas_hash", "")
        webgl_hash = fingerprint.get("webgl_hash", "")
        platform = fingerprint.get("platform", "")
        screen_res = fingerprint.get("screen_resolution", "")

        anomalies = []

        # Check for suspicious user agent patterns
        for pattern in SUSPICIOUS_UA_PATTERNS:
            if re.search(pattern, user_agent, re.IGNORECASE):
                anomalies.append(f"suspicious_ua_pattern: {pattern}")

        # Check for headless browser indicators
        if "headless" in user_agent.lower():
            anomalies.append("headless_browser_detected")

        # Platform/UA consistency check
        if platform:
            ua_lower = user_agent.lower()
            platform_lower = platform.lower()
            if "win" in platform_lower and "mac" in ua_lower and "win" not in ua_lower:
                anomalies.append("platform_ua_mismatch")
            elif "linux" in platform_lower and "windows" in ua_lower:
                anomalies.append("platform_ua_mismatch")

        # Check for empty/missing fingerprints (privacy tools or spoofing)
        if not canvas_hash or len(canvas_hash) < 8:
            anomalies.append("missing_canvas_fingerprint")
        if not webgl_hash or len(webgl_hash) < 8:
            anomalies.append("missing_webgl_fingerprint")

        # Screen resolution sanity check
        if screen_res:
            try:
                parts = screen_res.split("x")
                if len(parts) == 2:
                    w, h = int(parts[0]), int(parts[1])
                    if w < 200 or h < 200:
                        anomalies.append("suspicious_screen_resolution")
                    elif w > 7680 or h > 4320:
                        anomalies.append("unusually_high_resolution")
            except (ValueError, IndexError):
                anomalies.append("invalid_screen_resolution_format")

        # Generate a composite fingerprint hash for session tracking
        composite = f"{user_agent}:{canvas_hash}:{webgl_hash}:{platform}:{screen_res}"
        fingerprint_hash = hashlib.sha256(composite.encode()).hexdigest()[:16]

        return {
            "fingerprint_hash": fingerprint_hash,
            "anomalies": anomalies,
            "anomaly_count": len(anomalies),
            "is_consistent": len(anomalies) == 0,
            "user_agent_summary": user_agent[:100],
            "has_canvas_fp": bool(canvas_hash),
            "has_webgl_fp": bool(webgl_hash),
        }

    def _check_ip_geo(self, fingerprint: Dict[str, Any]) -> Dict[str, Any]:
        """
        Basic IP/geolocation sanity check.
        In production, this would query an IP geolocation API.
        For the prototype, we do basic validation.
        """
        ip = fingerprint.get("ip_address", "")
        timezone = fingerprint.get("timezone", "")

        issues = []

        # Check for known VPN/proxy indicators
        if ip:
            # Private IP ranges (not suspicious per se, but notable)
            private_ranges = [
                ip.startswith("10."),
                ip.startswith("172.16.") or ip.startswith("172.17."),
                ip.startswith("192.168."),
                ip.startswith("127."),
            ]
            is_private = any(private_ranges)

            # Localhost
            if ip in ["127.0.0.1", "::1", "localhost"]:
                is_private = True

        else:
            is_private = True
            issues.append("no_ip_provided")

        # Timezone check
        if timezone:
            # For India-focused onboarding, expected timezone is IST (UTC+5:30)
            indian_timezones = ["Asia/Kolkata", "Asia/Calcutta", "IST", "UTC+5:30", "UTC+05:30"]
            is_indian_tz = any(tz.lower() in timezone.lower() for tz in indian_timezones)
        else:
            is_indian_tz = None
            issues.append("no_timezone_provided")

        return {
            "ip_address": ip[:20] if ip else "N/A",
            "is_private_ip": is_private,
            "timezone": timezone,
            "is_indian_timezone": is_indian_tz,
            "geo_issues": issues,
            "geo_risk": "low" if not issues else "medium",
        }

    async def analyze(
        self,
        device_fingerprint: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Main analysis entry point for the Device Integrity Agent.

        Args:
            device_fingerprint: Browser/device fingerprint data from client

        Returns:
            Agent verdict with confidence score
        """
        start_time = time.time()

        if not device_fingerprint:
            return {
                "agent": "device",
                "verdict": "suspicious",
                "confidence": 0.3,
                "details": {"error": "No device fingerprint provided"},
                "processing_time_ms": round((time.time() - start_time) * 1000, 2),
            }

        # Convert Pydantic model to dict if needed
        if hasattr(device_fingerprint, "model_dump"):
            fp_dict = device_fingerprint.model_dump()
        elif hasattr(device_fingerprint, "dict"):
            fp_dict = device_fingerprint.dict()
        else:
            fp_dict = dict(device_fingerprint)

        # 1. Virtual camera check
        vcam_result = self._check_virtual_camera(fp_dict)

        # 2. Browser fingerprint analysis
        fp_result = self._analyze_browser_fingerprint(fp_dict)

        # 3. IP/geo sanity check
        geo_result = self._check_ip_geo(fp_dict)

        # --- Score computation ---
        scores = []

        # Virtual camera score (critical signal)
        vcam_score = 0.0 if vcam_result["virtual_camera_detected"] else 1.0
        scores.append(("virtual_camera", vcam_score, 0.40))

        # Browser fingerprint consistency score
        fp_score = 1.0 if fp_result["is_consistent"] else max(0.2, 1.0 - fp_result["anomaly_count"] * 0.2)
        scores.append(("fingerprint", fp_score, 0.35))

        # Geo sanity score
        geo_score = 1.0
        if geo_result["geo_issues"]:
            geo_score -= len(geo_result["geo_issues"]) * 0.15
        geo_score = max(0.2, geo_score)
        scores.append(("geo", geo_score, 0.25))

        # Weighted confidence
        confidence = sum(score * weight for _, score, weight in scores)
        confidence = round(max(0, min(1, confidence)), 3)

        # Determine verdict
        # Virtual camera is a hard fail
        if vcam_result["virtual_camera_detected"]:
            verdict = "suspicious"
            confidence = min(confidence, 0.3)
        elif confidence >= 0.6:
            verdict = "clean"
        else:
            verdict = "suspicious"

        processing_time = round((time.time() - start_time) * 1000, 2)

        return {
            "agent": "device",
            "verdict": verdict,
            "confidence": confidence,
            "details": {
                "virtual_camera": vcam_result,
                "browser_fingerprint": fp_result,
                "geo_check": geo_result,
                "score_breakdown": {
                    "vcam_score": round(vcam_score, 3),
                    "fingerprint_score": round(fp_score, 3),
                    "geo_score": round(geo_score, 3),
                },
            },
            "processing_time_ms": processing_time,
        }
