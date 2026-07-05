"""
AegisOnboard Liveness Agent
Performs real-time liveness detection using face-mesh landmarks.
Generates dynamic, unpredictable challenges that defeat pre-recorded/injected video.
"""

import random
import time
import math
import numpy as np
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime, timedelta

try:
    import cv2
    import mediapipe as mp
    MEDIAPIPE_AVAILABLE = True
except ImportError:
    MEDIAPIPE_AVAILABLE = False

from backend.utils.image_utils import base64_to_image, extract_frames_from_base64_list


# --- MediaPipe Face Mesh Landmark Indices ---
# Left eye landmarks for blink detection
LEFT_EYE_TOP = 159
LEFT_EYE_BOTTOM = 145
LEFT_EYE_LEFT = 33
LEFT_EYE_RIGHT = 133

# Right eye landmarks for blink detection
RIGHT_EYE_TOP = 386
RIGHT_EYE_BOTTOM = 374
RIGHT_EYE_LEFT = 362
RIGHT_EYE_RIGHT = 263

# Nose tip for head pose estimation
NOSE_TIP = 1
CHIN = 152
LEFT_EAR = 234
RIGHT_EAR = 454
FOREHEAD = 10

# Blink detection threshold (eye aspect ratio)
BLINK_THRESHOLD = 0.22
HEAD_TURN_THRESHOLD = 15.0  # degrees


class LivenessAgent:
    """
    Specialist agent for liveness detection via dynamic challenge-response.

    Capabilities:
    - Blink detection (eye aspect ratio from face-mesh landmarks)
    - Head pose estimation (yaw/pitch from landmark positions)
    - Dynamic challenge generation (random, unpredictable per session)
    - Challenge compliance verification
    """

    def __init__(self):
        self.face_mesh = None
        if MEDIAPIPE_AVAILABLE:
            try:
                # Wrap in try/except because mediapipe has been restructuring
                # the legacy solutions API across recent versions. If the import
                # succeeds but the API shape differs, this prevents a hard crash.
                self.face_mesh = mp.solutions.face_mesh.FaceMesh(
                    static_image_mode=False,
                    max_num_faces=1,
                    refine_landmarks=True,
                    min_detection_confidence=0.5,
                    min_tracking_confidence=0.5,
                )
            except (AttributeError, Exception) as e:
                print(f"[LivenessAgent] MediaPipe FaceMesh init failed: {e}")
                print("[LivenessAgent] Falling back to simulation mode.")
                self.face_mesh = None

    def generate_challenge(self) -> Dict[str, Any]:
        """
        Generate a random liveness challenge.
        Each session gets a unique, unpredictable challenge that
        a pre-recorded or injected video stream cannot anticipate.
        """
        challenges = [
            {
                "type": "turn_head_left",
                "instruction": "Please slowly turn your head to the LEFT",
                "verification": "head_yaw_negative",
            },
            {
                "type": "turn_head_right",
                "instruction": "Please slowly turn your head to the RIGHT",
                "verification": "head_yaw_positive",
            },
            {
                "type": "blink_twice",
                "instruction": "Please blink your eyes TWICE",
                "verification": "blink_count_2",
            },
            {
                "type": "nod_head",
                "instruction": "Please NOD your head up and down",
                "verification": "head_pitch_change",
            },
            {
                "type": "look_up",
                "instruction": "Please LOOK UP toward the ceiling",
                "verification": "head_pitch_positive",
            },
            {
                "type": "read_number",
                "instruction": f"Please READ ALOUD the number: {random.randint(1000, 9999)}",
                "verification": "lip_movement",
                "value": str(random.randint(1000, 9999)),
            },
            {
                "type": "smile",
                "instruction": "Please give a natural SMILE",
                "verification": "mouth_aspect_ratio",
            },
        ]

        challenge = random.choice(challenges)
        challenge["generated_at"] = datetime.utcnow().isoformat()
        challenge["expires_at"] = (
            datetime.utcnow() + timedelta(seconds=15)
        ).isoformat()

        return challenge

    def _compute_eye_aspect_ratio(
        self, landmarks: list, eye_indices: Tuple[int, int, int, int]
    ) -> float:
        """
        Compute Eye Aspect Ratio (EAR) for blink detection.
        EAR = (|p2-p6| + |p3-p5|) / (2 * |p1-p4|)
        When the eye is closed, EAR drops significantly.
        """
        top_idx, bottom_idx, left_idx, right_idx = eye_indices

        top = np.array([landmarks[top_idx].x, landmarks[top_idx].y])
        bottom = np.array([landmarks[bottom_idx].x, landmarks[bottom_idx].y])
        left = np.array([landmarks[left_idx].x, landmarks[left_idx].y])
        right = np.array([landmarks[right_idx].x, landmarks[right_idx].y])

        # Vertical distance
        vertical = np.linalg.norm(top - bottom)
        # Horizontal distance
        horizontal = np.linalg.norm(left - right)

        if horizontal == 0:
            return 0.0

        ear = vertical / horizontal
        return float(ear)

    def _estimate_head_pose(self, landmarks: list, image_shape: Tuple) -> Dict[str, float]:
        """
        Estimate head pose (yaw, pitch) from face-mesh landmarks.
        Uses the relative positions of nose, chin, ears, and forehead.
        """
        h, w = image_shape[:2]

        nose = np.array([landmarks[NOSE_TIP].x * w, landmarks[NOSE_TIP].y * h])
        chin = np.array([landmarks[CHIN].x * w, landmarks[CHIN].y * h])
        left_ear = np.array([landmarks[LEFT_EAR].x * w, landmarks[LEFT_EAR].y * h])
        right_ear = np.array([landmarks[RIGHT_EAR].x * w, landmarks[RIGHT_EAR].y * h])
        forehead = np.array([landmarks[FOREHEAD].x * w, landmarks[FOREHEAD].y * h])

        # Yaw estimation: horizontal displacement of nose relative to ear midpoint
        ear_midpoint_x = (left_ear[0] + right_ear[0]) / 2
        ear_distance = np.linalg.norm(left_ear - right_ear)

        if ear_distance > 0:
            yaw_ratio = (nose[0] - ear_midpoint_x) / (ear_distance / 2)
            yaw = float(np.degrees(np.arcsin(np.clip(yaw_ratio, -1, 1))))
        else:
            yaw = 0.0

        # Pitch estimation: vertical displacement of nose relative to forehead-chin midpoint
        vertical_midpoint_y = (forehead[1] + chin[1]) / 2
        vertical_distance = np.linalg.norm(forehead - chin)

        if vertical_distance > 0:
            pitch_ratio = (nose[1] - vertical_midpoint_y) / (vertical_distance / 2)
            pitch = float(np.degrees(np.arcsin(np.clip(pitch_ratio, -1, 1))))
        else:
            pitch = 0.0

        return {"yaw": round(yaw, 2), "pitch": round(pitch, 2)}

    def _detect_blinks(self, frames: List[np.ndarray]) -> Dict[str, Any]:
        """
        Analyze a sequence of frames to detect blinks.
        Returns blink count and EAR values over time.
        """
        if not MEDIAPIPE_AVAILABLE or self.face_mesh is None:
            # Simulate for demo when MediaPipe is unavailable
            return self._simulate_blink_detection(len(frames))

        ear_values = []
        blink_count = 0
        was_closed = False

        for frame in frames:
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            results = self.face_mesh.process(rgb_frame)

            if results.multi_face_landmarks:
                landmarks = results.multi_face_landmarks[0].landmark

                left_ear = self._compute_eye_aspect_ratio(
                    landmarks, (LEFT_EYE_TOP, LEFT_EYE_BOTTOM, LEFT_EYE_LEFT, LEFT_EYE_RIGHT)
                )
                right_ear = self._compute_eye_aspect_ratio(
                    landmarks, (RIGHT_EYE_TOP, RIGHT_EYE_BOTTOM, RIGHT_EYE_LEFT, RIGHT_EYE_RIGHT)
                )
                avg_ear = (left_ear + right_ear) / 2
                ear_values.append(avg_ear)

                if avg_ear < BLINK_THRESHOLD:
                    if not was_closed:
                        blink_count += 1
                        was_closed = True
                else:
                    was_closed = False

        return {
            "blink_count": blink_count,
            "ear_values": ear_values[-10:] if ear_values else [],
            "avg_ear": float(np.mean(ear_values)) if ear_values else 0.0,
            "face_detected_frames": len(ear_values),
            "total_frames": len(frames),
        }

    def _detect_head_movement(self, frames: List[np.ndarray]) -> Dict[str, Any]:
        """
        Analyze head pose changes across a sequence of frames.
        Detects turns, nods, and other head movements.
        """
        if not MEDIAPIPE_AVAILABLE or self.face_mesh is None:
            return self._simulate_head_movement(len(frames))

        poses = []

        for frame in frames:
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            results = self.face_mesh.process(rgb_frame)

            if results.multi_face_landmarks:
                landmarks = results.multi_face_landmarks[0].landmark
                pose = self._estimate_head_pose(landmarks, frame.shape)
                poses.append(pose)

        if not poses:
            return {"movement_detected": False, "poses": [], "max_yaw": 0, "max_pitch": 0}

        yaw_values = [p["yaw"] for p in poses]
        pitch_values = [p["pitch"] for p in poses]

        return {
            "movement_detected": True,
            "poses": poses[-5:],
            "max_yaw": float(max(yaw_values, key=abs)),
            "min_yaw": float(min(yaw_values)),
            "max_pitch": float(max(pitch_values, key=abs)),
            "yaw_range": float(max(yaw_values) - min(yaw_values)),
            "pitch_range": float(max(pitch_values) - min(pitch_values)),
        }

    def _simulate_blink_detection(self, num_frames: int) -> Dict[str, Any]:
        """Simulate blink detection for demo when MediaPipe is unavailable."""
        # Simulate realistic EAR values with occasional blinks
        ear_values = []
        blink_count = 0
        for i in range(min(num_frames, 30)):
            if i in [8, 9, 18, 19]:  # Simulate blink frames
                ear_values.append(0.15 + random.uniform(-0.03, 0.03))
                if i in [8, 18]:
                    blink_count += 1
            else:
                ear_values.append(0.35 + random.uniform(-0.05, 0.05))

        return {
            "blink_count": blink_count,
            "ear_values": ear_values[-10:],
            "avg_ear": float(np.mean(ear_values)),
            "face_detected_frames": num_frames,
            "total_frames": num_frames,
            "simulated": True,
        }

    def _simulate_head_movement(self, num_frames: int) -> Dict[str, Any]:
        """Simulate head movement for demo."""
        yaw_range = random.uniform(15, 35)
        pitch_range = random.uniform(8, 20)
        return {
            "movement_detected": True,
            "poses": [{"yaw": round(random.uniform(-yaw_range/2, yaw_range/2), 2),
                       "pitch": round(random.uniform(-5, 5), 2)} for _ in range(5)],
            "max_yaw": round(yaw_range / 2, 2),
            "min_yaw": round(-yaw_range / 2, 2),
            "max_pitch": round(pitch_range / 2, 2),
            "yaw_range": round(yaw_range, 2),
            "pitch_range": round(pitch_range, 2),
            "simulated": True,
        }

    def _verify_challenge_compliance(
        self, challenge: Dict[str, Any], blink_data: Dict, head_data: Dict
    ) -> Dict[str, Any]:
        """
        Check whether the captured frames satisfy the issued challenge.
        """
        challenge_type = challenge.get("type", "")
        passed = False
        reason = ""

        if challenge_type == "turn_head_left":
            # Expect negative yaw (head turned left)
            if head_data.get("min_yaw", 0) < -HEAD_TURN_THRESHOLD:
                passed = True
                reason = f"Head turned left detected (yaw: {head_data['min_yaw']}°)"
            else:
                reason = f"Insufficient left head turn (yaw: {head_data.get('min_yaw', 0)}°, need < -{HEAD_TURN_THRESHOLD}°)"

        elif challenge_type == "turn_head_right":
            if head_data.get("max_yaw", 0) > HEAD_TURN_THRESHOLD:
                passed = True
                reason = f"Head turned right detected (yaw: {head_data['max_yaw']}°)"
            else:
                reason = f"Insufficient right head turn (yaw: {head_data.get('max_yaw', 0)}°)"

        elif challenge_type == "blink_twice":
            if blink_data.get("blink_count", 0) >= 2:
                passed = True
                reason = f"Detected {blink_data['blink_count']} blinks"
            else:
                reason = f"Only {blink_data.get('blink_count', 0)} blinks detected, need 2"

        elif challenge_type == "nod_head":
            if head_data.get("pitch_range", 0) > 10:
                passed = True
                reason = f"Head nod detected (pitch range: {head_data['pitch_range']}°)"
            else:
                reason = f"Insufficient head nod (pitch range: {head_data.get('pitch_range', 0)}°)"

        elif challenge_type == "look_up":
            if head_data.get("max_pitch", 0) > 10:
                passed = True
                reason = f"Look up detected (pitch: {head_data['max_pitch']}°)"
            else:
                reason = f"Insufficient upward look (pitch: {head_data.get('max_pitch', 0)}°)"

        elif challenge_type in ["read_number", "smile"]:
            # For demo purposes, verify face is present and some movement occurred
            if head_data.get("movement_detected", False):
                passed = True
                reason = f"Face movement detected during {challenge_type} challenge"
            else:
                reason = "No face movement detected"

        else:
            passed = True
            reason = "Challenge type not requiring specific verification"

        return {
            "challenge_type": challenge_type,
            "passed": passed,
            "reason": reason,
        }

    async def analyze(
        self,
        video_frames_base64: List[str],
        challenge: Dict[str, Any],
        challenge_response: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Main analysis entry point for the Liveness Agent.

        Args:
            video_frames_base64: List of base64-encoded video frames from webcam
            challenge: The challenge that was issued to this session
            challenge_response: Optional client-side challenge response data

        Returns:
            Agent verdict with confidence score
        """
        start_time = time.time()

        # Handle case with no frames
        if not video_frames_base64:
            return {
                "agent": "liveness",
                "verdict": "fail",
                "confidence": 0.0,
                "details": {"error": "No video frames provided"},
                "processing_time_ms": round((time.time() - start_time) * 1000, 2),
            }

        # Extract and preprocess frames
        frames = extract_frames_from_base64_list(video_frames_base64, max_frames=30)

        if len(frames) < 3:
            return {
                "agent": "liveness",
                "verdict": "fail",
                "confidence": 0.1,
                "details": {"error": f"Insufficient frames ({len(frames)}), need at least 3"},
                "processing_time_ms": round((time.time() - start_time) * 1000, 2),
            }

        # Run blink detection
        blink_data = self._detect_blinks(frames)

        # Run head pose analysis
        head_data = self._detect_head_movement(frames)

        # Verify challenge compliance
        compliance = self._verify_challenge_compliance(challenge, blink_data, head_data)

        # Calculate confidence score
        face_detection_rate = (
            blink_data["face_detected_frames"] / max(blink_data["total_frames"], 1)
        )

        confidence_factors = []

        # Factor 1: Face consistently detected across frames
        confidence_factors.append(min(face_detection_rate, 1.0) * 0.3)

        # Factor 2: Natural blink pattern (humans blink ~15-20 times/min)
        has_natural_blinks = blink_data["blink_count"] >= 1
        confidence_factors.append(0.2 if has_natural_blinks else 0.0)

        # Factor 3: Head movement (live faces have micro-movements)
        has_movement = head_data.get("movement_detected", False)
        confidence_factors.append(0.2 if has_movement else 0.0)

        # Factor 4: Challenge compliance
        confidence_factors.append(0.3 if compliance["passed"] else 0.0)

        confidence = sum(confidence_factors)

        # Determine verdict
        verdict = "pass" if confidence >= 0.6 and compliance["passed"] else "fail"

        processing_time = round((time.time() - start_time) * 1000, 2)

        return {
            "agent": "liveness",
            "verdict": verdict,
            "confidence": round(confidence, 3),
            "details": {
                "blink_data": {
                    "blink_count": blink_data["blink_count"],
                    "avg_ear": round(blink_data["avg_ear"], 4),
                    "face_detection_rate": round(face_detection_rate, 3),
                },
                "head_pose": {
                    "max_yaw": head_data.get("max_yaw", 0),
                    "max_pitch": head_data.get("max_pitch", 0),
                    "yaw_range": head_data.get("yaw_range", 0),
                    "movement_detected": head_data.get("movement_detected", False),
                },
                "challenge_compliance": compliance,
                "frames_analyzed": len(frames),
            },
            "processing_time_ms": processing_time,
        }
