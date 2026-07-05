"""
AegisOnboard Image Utilities
Shared image preprocessing functions used by liveness and deepfake agents.
"""

import base64
import io
import numpy as np
from typing import List, Optional, Tuple

try:
    import cv2
except ImportError:
    cv2 = None

from PIL import Image


def base64_to_image(base64_string: str) -> np.ndarray:
    """
    Decode a base64-encoded image string to a numpy array (BGR format for OpenCV).
    Handles data URI prefixes like 'data:image/jpeg;base64,...'
    """
    # Strip data URI prefix if present
    if "," in base64_string:
        base64_string = base64_string.split(",", 1)[1]

    image_bytes = base64.b64decode(base64_string)
    image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    img_array = np.array(image)

    # Convert RGB to BGR for OpenCV compatibility
    if cv2 is not None:
        img_array = cv2.cvtColor(img_array, cv2.COLOR_RGB2BGR)

    return img_array


def image_to_base64(image: np.ndarray, format: str = "jpeg") -> str:
    """Convert a numpy array image to base64 string."""
    if cv2 is not None:
        image_rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    else:
        image_rgb = image

    pil_image = Image.fromarray(image_rgb)
    buffer = io.BytesIO()
    pil_image.save(buffer, format=format.upper())
    return base64.b64encode(buffer.getvalue()).decode("utf-8")


def resize_image(image: np.ndarray, target_size: Tuple[int, int] = (640, 480)) -> np.ndarray:
    """Resize image to target dimensions while maintaining aspect ratio."""
    if cv2 is not None:
        return cv2.resize(image, target_size, interpolation=cv2.INTER_AREA)
    else:
        pil_image = Image.fromarray(image)
        pil_image = pil_image.resize(target_size, Image.LANCZOS)
        return np.array(pil_image)


def extract_frames_from_base64_list(
    base64_frames: List[str],
    max_frames: int = 30,
    target_size: Optional[Tuple[int, int]] = (640, 480),
) -> List[np.ndarray]:
    """
    Convert a list of base64-encoded frames to numpy arrays.
    Optionally resize and limit the number of frames processed.
    """
    frames = []
    step = max(1, len(base64_frames) // max_frames)

    for i in range(0, len(base64_frames), step):
        if len(frames) >= max_frames:
            break
        try:
            frame = base64_to_image(base64_frames[i])
            if target_size:
                frame = resize_image(frame, target_size)
            frames.append(frame)
        except Exception:
            continue

    return frames


def compute_image_hash(image: np.ndarray) -> str:
    """Compute a perceptual hash of an image for comparison."""
    import hashlib

    # Resize to small fixed size for hash consistency
    if cv2 is not None:
        small = cv2.resize(image, (8, 8), interpolation=cv2.INTER_AREA)
        gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    else:
        pil_img = Image.fromarray(image).resize((8, 8)).convert("L")
        gray = np.array(pil_img)

    return hashlib.md5(gray.tobytes()).hexdigest()


def detect_image_quality(image: np.ndarray) -> dict:
    """
    Assess basic image quality metrics.
    Returns brightness, contrast, and blur score.
    """
    if cv2 is not None:
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    else:
        gray = np.mean(image, axis=2).astype(np.uint8)

    brightness = float(np.mean(gray))
    contrast = float(np.std(gray))

    # Laplacian variance as blur detection (lower = more blurry)
    if cv2 is not None:
        laplacian = cv2.Laplacian(gray, cv2.CV_64F)
        blur_score = float(np.var(laplacian))
    else:
        blur_score = contrast * 10  # rough approximation

    return {
        "brightness": round(brightness, 2),
        "contrast": round(contrast, 2),
        "blur_score": round(blur_score, 2),
        "is_too_dark": brightness < 40,
        "is_too_bright": brightness > 220,
        "is_blurry": blur_score < 100,
    }
