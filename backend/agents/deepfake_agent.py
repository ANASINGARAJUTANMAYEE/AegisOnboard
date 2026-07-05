"""
AegisOnboard Deepfake Detection Agent
Detects AI-generated/manipulated faces using frequency-domain analysis
and frame-to-frame consistency checks.
"""

import time
import numpy as np
from typing import Dict, Any, List, Optional

try:
    import cv2
    CV2_AVAILABLE = True
except ImportError:
    CV2_AVAILABLE = False

from scipy import fftpack
from backend.utils.image_utils import base64_to_image, extract_frames_from_base64_list


class DeepfakeAgent:
    """
    Specialist agent for deepfake and synthetic media detection.

    Detection methods:
    1. FFT (Fast Fourier Transform) frequency-domain analysis:
       GAN-generated faces leave characteristic artifacts in the frequency spectrum
       (checkerboard patterns, missing high-frequency detail).

    2. Frame-to-frame consistency analysis:
       Face-swap deepfakes often show temporal discontinuities (flickering edges,
       inconsistent lighting between consecutive frames).

    3. Statistical anomaly detection:
       Synthetic faces tend to have unnaturally smooth skin texture and
       abnormal noise patterns compared to real camera captures.
    """

    def __init__(self):
        # Thresholds calibrated for demo — production would use trained models
        self.fft_artifact_threshold = 0.45
        self.consistency_threshold = 0.85
        self.noise_threshold = 0.3

    def _compute_fft_spectrum(self, image: np.ndarray) -> Dict[str, float]:
        """
        Compute the 2D FFT of an image and analyze frequency distribution.

        GAN-generated images often exhibit:
        - Periodic artifacts visible as peaks in the frequency domain
        - Reduced high-frequency components (over-smoothing)
        - Characteristic spectral signatures absent in real photos
        """
        # Convert to grayscale
        if len(image.shape) == 3:
            if CV2_AVAILABLE:
                gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            else:
                gray = np.mean(image, axis=2).astype(np.uint8)
        else:
            gray = image

        # Resize to consistent size for comparable analysis
        if CV2_AVAILABLE:
            gray = cv2.resize(gray, (256, 256))
        else:
            from PIL import Image as PILImage
            pil_img = PILImage.fromarray(gray).resize((256, 256))
            gray = np.array(pil_img)

        # Compute 2D FFT
        f_transform = fftpack.fft2(gray.astype(np.float64))
        f_shifted = fftpack.fftshift(f_transform)
        magnitude = np.abs(f_shifted)

        # Log-scale magnitude spectrum
        log_magnitude = np.log1p(magnitude)

        # Analyze frequency distribution
        h, w = log_magnitude.shape
        center_y, center_x = h // 2, w // 2

        # Radial frequency bins
        y_coords, x_coords = np.ogrid[:h, :w]
        distances = np.sqrt((y_coords - center_y) ** 2 + (x_coords - center_x) ** 2)

        # Low frequency (center), mid frequency, high frequency energy
        low_mask = distances < (min(h, w) * 0.1)
        mid_mask = (distances >= (min(h, w) * 0.1)) & (distances < (min(h, w) * 0.35))
        high_mask = distances >= (min(h, w) * 0.35)

        total_energy = np.sum(log_magnitude)
        low_energy = np.sum(log_magnitude[low_mask]) / max(total_energy, 1e-10)
        mid_energy = np.sum(log_magnitude[mid_mask]) / max(total_energy, 1e-10)
        high_energy = np.sum(log_magnitude[high_mask]) / max(total_energy, 1e-10)

        # GAN artifact score: ratio imbalance between frequency bands
        # Real images have more balanced distribution; GANs over-concentrate in low/mid
        frequency_imbalance = low_energy / max(high_energy, 1e-10)

        # Check for periodic artifacts (peaks in the spectrum)
        # Normalize and look for outlier peaks
        norm_magnitude = log_magnitude / max(np.max(log_magnitude), 1e-10)
        peak_threshold = np.mean(norm_magnitude) + 3 * np.std(norm_magnitude)
        artifact_peaks = np.sum(norm_magnitude > peak_threshold)
        artifact_density = artifact_peaks / max(norm_magnitude.size, 1)

        return {
            "low_frequency_ratio": round(float(low_energy), 4),
            "mid_frequency_ratio": round(float(mid_energy), 4),
            "high_frequency_ratio": round(float(high_energy), 4),
            "frequency_imbalance": round(float(frequency_imbalance), 4),
            "artifact_density": round(float(artifact_density), 6),
            "total_energy": round(float(total_energy), 2),
        }

    def _compute_frame_consistency(self, frames: List[np.ndarray]) -> Dict[str, float]:
        """
        Analyze temporal consistency between consecutive frames.

        Face-swap deepfakes often exhibit:
        - Sudden brightness/color shifts at face boundaries
        - Inconsistent facial feature positions between frames
        - Edge artifacts where the swapped face meets the original skin
        """
        if len(frames) < 2:
            return {
                "avg_consistency": 1.0,
                "min_consistency": 1.0,
                "consistency_std": 0.0,
                "sudden_changes": 0,
                "frames_analyzed": len(frames),
            }

        consistencies = []
        sudden_changes = 0

        for i in range(1, len(frames)):
            prev_frame = frames[i - 1].astype(np.float64)
            curr_frame = frames[i].astype(np.float64)

            # Ensure same shape
            if prev_frame.shape != curr_frame.shape:
                continue

            # Structural similarity approximation (simplified SSIM)
            # Mean of absolute differences
            diff = np.abs(prev_frame - curr_frame)
            mean_diff = np.mean(diff)

            # Normalize to 0-1 range (0 = identical, 1 = completely different)
            max_possible_diff = 255.0
            normalized_diff = mean_diff / max_possible_diff

            # Consistency = 1 - normalized_diff
            consistency = 1.0 - normalized_diff
            consistencies.append(consistency)

            # Detect sudden changes (potential face-swap discontinuity)
            if normalized_diff > 0.15:
                sudden_changes += 1

        if not consistencies:
            return {
                "avg_consistency": 1.0,
                "min_consistency": 1.0,
                "consistency_std": 0.0,
                "sudden_changes": 0,
                "frames_analyzed": 0,
            }

        return {
            "avg_consistency": round(float(np.mean(consistencies)), 4),
            "min_consistency": round(float(np.min(consistencies)), 4),
            "consistency_std": round(float(np.std(consistencies)), 4),
            "sudden_changes": sudden_changes,
            "frames_analyzed": len(consistencies),
        }

    def _analyze_noise_pattern(self, image: np.ndarray) -> Dict[str, float]:
        """
        Analyze the noise pattern of an image.

        Real camera captures have characteristic sensor noise patterns.
        GAN-generated images have artificially uniform or structured noise.
        """
        if len(image.shape) == 3:
            if CV2_AVAILABLE:
                gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            else:
                gray = np.mean(image, axis=2).astype(np.uint8)
        else:
            gray = image

        gray = gray.astype(np.float64)

        # Extract noise using Laplacian filter (high-pass)
        if CV2_AVAILABLE:
            noise = cv2.Laplacian(gray, cv2.CV_64F)
        else:
            # Simple edge detection as fallback
            noise = np.diff(gray, axis=0)[:, :-1] + np.diff(gray, axis=1)[:-1, :]

        noise_std = float(np.std(noise))
        noise_mean = float(np.mean(np.abs(noise)))

        # Kurtosis of noise distribution
        # Real noise is typically Gaussian (kurtosis ~ 3)
        # GAN noise may have different distribution
        noise_flat = noise.flatten()
        if len(noise_flat) > 0 and np.std(noise_flat) > 0:
            kurtosis = float(
                np.mean(((noise_flat - np.mean(noise_flat)) / np.std(noise_flat)) ** 4)
            )
        else:
            kurtosis = 3.0

        # Uniformity check: divide image into patches and check noise variance consistency
        patch_size = 32
        h, w = gray.shape[:2]
        patch_variances = []
        for y in range(0, h - patch_size, patch_size):
            for x in range(0, w - patch_size, patch_size):
                patch = gray[y : y + patch_size, x : x + patch_size]
                patch_variances.append(float(np.var(patch)))

        noise_uniformity = float(np.std(patch_variances)) if patch_variances else 0.0

        return {
            "noise_std": round(noise_std, 4),
            "noise_mean": round(noise_mean, 4),
            "noise_kurtosis": round(kurtosis, 4),
            "noise_uniformity": round(noise_uniformity, 4),
            "is_suspiciously_smooth": noise_std < 5.0,
            "is_suspiciously_uniform": noise_uniformity < 50.0,
        }

    async def analyze(
        self,
        video_frames_base64: List[str],
    ) -> Dict[str, Any]:
        """
        Main analysis entry point for the Deepfake Agent.

        Runs FFT analysis, frame consistency checks, and noise pattern analysis
        on the provided video frames to detect synthetic/manipulated media.
        """
        start_time = time.time()

        if not video_frames_base64:
            return {
                "agent": "deepfake",
                "verdict": "synthetic",
                "confidence": 0.0,
                "details": {"error": "No video frames provided"},
                "processing_time_ms": round((time.time() - start_time) * 1000, 2),
            }

        # Extract frames
        frames = extract_frames_from_base64_list(video_frames_base64, max_frames=20)

        if not frames:
            return {
                "agent": "deepfake",
                "verdict": "synthetic",
                "confidence": 0.0,
                "details": {"error": "Could not decode any frames"},
                "processing_time_ms": round((time.time() - start_time) * 1000, 2),
            }

        # 1. FFT analysis on multiple frames
        fft_results = []
        for frame in frames[:5]:  # Analyze first 5 frames for efficiency
            fft_result = self._compute_fft_spectrum(frame)
            fft_results.append(fft_result)

        # Average FFT metrics
        avg_frequency_imbalance = np.mean([r["frequency_imbalance"] for r in fft_results])
        avg_artifact_density = np.mean([r["artifact_density"] for r in fft_results])
        avg_high_freq = np.mean([r["high_frequency_ratio"] for r in fft_results])

        # 2. Frame consistency
        consistency_data = self._compute_frame_consistency(frames)

        # 3. Noise pattern analysis on first frame
        noise_data = self._analyze_noise_pattern(frames[0])

        # --- Score computation ---
        # Higher score = more likely REAL (not deepfake)
        scores = []

        # FFT score: balanced frequency = more likely real
        # High imbalance suggests GAN artifacts
        fft_score = 1.0 - min(avg_frequency_imbalance / 20.0, 1.0)
        fft_score = max(0, min(1, fft_score))
        scores.append(("fft", fft_score, 0.35))

        # Consistency score: natural video has high frame-to-frame consistency
        consistency_score = consistency_data["avg_consistency"]
        # Penalize sudden changes
        sudden_penalty = min(consistency_data["sudden_changes"] * 0.15, 0.5)
        consistency_score = max(0, consistency_score - sudden_penalty)
        scores.append(("consistency", consistency_score, 0.35))

        # Noise score: natural camera noise pattern
        noise_score = 0.5
        if noise_data["is_suspiciously_smooth"]:
            noise_score -= 0.3
        if noise_data["is_suspiciously_uniform"]:
            noise_score -= 0.2
        if 2.5 < noise_data["noise_kurtosis"] < 4.0:
            noise_score += 0.3  # Near-Gaussian kurtosis = natural noise
        noise_score = max(0, min(1, noise_score))
        scores.append(("noise", noise_score, 0.30))

        # Weighted confidence
        confidence = sum(score * weight for _, score, weight in scores)
        confidence = round(max(0, min(1, confidence)), 3)

        # Determine verdict
        verdict = "real" if confidence >= 0.55 else "synthetic"

        processing_time = round((time.time() - start_time) * 1000, 2)

        return {
            "agent": "deepfake",
            "verdict": verdict,
            "confidence": confidence,
            "details": {
                "fft_analysis": {
                    "avg_frequency_imbalance": round(float(avg_frequency_imbalance), 4),
                    "avg_artifact_density": round(float(avg_artifact_density), 6),
                    "avg_high_freq_ratio": round(float(avg_high_freq), 4),
                    "fft_score": round(fft_score, 3),
                },
                "frame_consistency": {
                    "avg_consistency": consistency_data["avg_consistency"],
                    "sudden_changes": consistency_data["sudden_changes"],
                    "consistency_score": round(consistency_score, 3),
                },
                "noise_analysis": {
                    "noise_std": noise_data["noise_std"],
                    "noise_kurtosis": noise_data["noise_kurtosis"],
                    "is_suspiciously_smooth": noise_data["is_suspiciously_smooth"],
                    "noise_score": round(noise_score, 3),
                },
                "frames_analyzed": len(frames),
            },
            "processing_time_ms": processing_time,
        }
