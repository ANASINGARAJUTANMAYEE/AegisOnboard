"""
AegisOnboard Document Forensics Agent
Analyzes uploaded identity documents for forgery indicators.
"""

import time
import re
import random
import numpy as np
from typing import Dict, Any, Optional, List

try:
    import cv2
    CV2_AVAILABLE = True
except ImportError:
    CV2_AVAILABLE = False

try:
    import pytesseract
    OCR_AVAILABLE = True
except ImportError:
    OCR_AVAILABLE = False

from PIL import Image as PILImage
from backend.utils.image_utils import base64_to_image


# --- MRZ (Machine Readable Zone) Checksum Weights ---
MRZ_WEIGHTS = [7, 3, 1]
MRZ_CHAR_VALUES = {str(i): i for i in range(10)}
MRZ_CHAR_VALUES.update({chr(i): i - 55 for i in range(65, 91)})  # A=10, B=11, ...
MRZ_CHAR_VALUES["<"] = 0


class DocumentAgent:
    """
    Specialist agent for identity document forensics.

    Detection methods:
    1. OCR text extraction & validation (Tesseract)
    2. MRZ checksum verification (for passport/ID documents)
    3. Font consistency analysis (detects text tampering)
    4. EXIF/metadata inspection (detects edited images)
    5. Document layout structure validation
    """

    def __init__(self):
        self.supported_types = ["aadhaar", "pan", "passport", "driving_license"]

    def _extract_text_ocr(self, image: np.ndarray) -> Dict[str, Any]:
        """
        Extract text from document image using Tesseract OCR.
        Returns extracted text, confidence, and word-level details.
        """
        if not OCR_AVAILABLE:
            return self._simulate_ocr(image)

        try:
            # Convert to PIL Image for pytesseract
            if CV2_AVAILABLE:
                rgb_image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            else:
                rgb_image = image

            pil_image = PILImage.fromarray(rgb_image)

            # Full text extraction
            text = pytesseract.image_to_string(pil_image, lang="eng")

            # Word-level data with confidence
            data = pytesseract.image_to_data(pil_image, output_type=pytesseract.Output.DICT)

            words = []
            confidences = []
            for i, word in enumerate(data["text"]):
                if word.strip():
                    conf = int(data["conf"][i]) if data["conf"][i] != "-1" else 0
                    words.append({"text": word, "confidence": conf})
                    if conf > 0:
                        confidences.append(conf)

            avg_confidence = float(np.mean(confidences)) if confidences else 0.0

            return {
                "full_text": text.strip(),
                "word_count": len(words),
                "avg_confidence": round(avg_confidence, 2),
                "low_confidence_words": sum(1 for w in words if w["confidence"] < 50),
                "words": words[:20],  # Limit for response size
                "ocr_available": True,
            }
        except Exception as e:
            return {
                "full_text": "",
                "word_count": 0,
                "avg_confidence": 0.0,
                "error": str(e),
                "ocr_available": True,
            }

    def _simulate_ocr(self, image: np.ndarray) -> Dict[str, Any]:
        """Simulate OCR results for demo when Tesseract is unavailable."""
        sample_texts = {
            "aadhaar": "GOVERNMENT OF INDIA\nUID: XXXX XXXX 1234\nName: DEMO USER\nDOB: 01/01/1990\nGender: M\nAddress: 123 Demo Street, Mumbai",
            "pan": "INCOME TAX DEPARTMENT\nPermanent Account Number\nABCDE1234F\nName: DEMO USER\nFather's Name: SAMPLE FATHER\nDOB: 01/01/1990",
            "passport": "PASSPORT\nINDIA\nSurname: USER\nGiven Names: DEMO\nNationality: INDIAN\nDate of Birth: 01 JAN 1990\nP<INDUSER<<DEMO<<<<<<<<<<<<<<<<<<\nL1234567<6IND9001011M3012315<<<<<<<<<<<04",
            "default": "IDENTITY DOCUMENT\nName: DEMO USER\nID: 1234567890\nIssued: 01/01/2020",
        }

        text = sample_texts.get("default", sample_texts["default"])
        words = text.split()

        return {
            "full_text": text,
            "word_count": len(words),
            "avg_confidence": 82.5,
            "low_confidence_words": 2,
            "words": [{"text": w, "confidence": random.randint(60, 99)} for w in words[:20]],
            "ocr_available": False,
            "simulated": True,
        }

    def _validate_mrz(self, text: str) -> Dict[str, Any]:
        """
        Validate Machine Readable Zone (MRZ) checksum.
        MRZ is present in passports and some ID cards.
        A forged document may have an invalid checksum.
        """
        # Find MRZ-like lines (44 chars for TD3 passport, 30 for TD1)
        mrz_lines = []
        for line in text.split("\n"):
            cleaned = line.strip().replace(" ", "")
            if len(cleaned) >= 28 and all(c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789<" for c in cleaned.upper()):
                mrz_lines.append(cleaned.upper())

        if not mrz_lines:
            return {
                "mrz_found": False,
                "valid": None,
                "details": "No MRZ detected in document",
            }

        # Verify MRZ checksum
        def compute_mrz_checksum(data: str) -> int:
            total = 0
            for i, char in enumerate(data):
                value = MRZ_CHAR_VALUES.get(char, 0)
                weight = MRZ_WEIGHTS[i % 3]
                total += value * weight
            return total % 10

        mrz_text = "".join(mrz_lines)
        checks_passed = 0
        checks_total = 0

        # Try to validate check digits at standard positions
        # For TD3 (passport): positions 9, 19, 27, 43 (0-indexed in line 2)
        if len(mrz_text) >= 44:
            # Check digit for document number (position 9 of line 2, chars 0-8)
            segment = mrz_text[44:53] if len(mrz_text) > 53 else mrz_text[:9]
            if len(segment) >= 9:
                check = segment[-1]
                data = segment[:-1]
                expected = compute_mrz_checksum(data)
                checks_total += 1
                if MRZ_CHAR_VALUES.get(check, -1) == expected:
                    checks_passed += 1

        valid = checks_passed == checks_total if checks_total > 0 else None

        return {
            "mrz_found": True,
            "mrz_text": mrz_text[:88],  # Limit output
            "checks_passed": checks_passed,
            "checks_total": checks_total,
            "valid": valid,
        }

    def _analyze_font_consistency(self, image: np.ndarray) -> Dict[str, Any]:
        """
        Analyze font consistency across the document.
        Tampered documents often have inconsistent font sizes, styles,
        or rendering quality where text has been replaced.
        """
        if len(image.shape) == 3:
            if CV2_AVAILABLE:
                gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            else:
                gray = np.mean(image, axis=2).astype(np.uint8)
        else:
            gray = image

        h, w = gray.shape

        # Divide into regions and compare local statistics
        regions = []
        region_size = min(h, w) // 4

        for y in range(0, h - region_size, region_size):
            for x in range(0, w - region_size, region_size):
                region = gray[y : y + region_size, x : x + region_size]
                regions.append({
                    "mean": float(np.mean(region)),
                    "std": float(np.std(region)),
                    "position": (y, x),
                })

        if len(regions) < 2:
            return {"consistent": True, "variance_score": 0.0, "regions_analyzed": 0}

        # Check variance of statistics across regions
        means = [r["mean"] for r in regions]
        stds = [r["std"] for r in regions]

        mean_variance = float(np.var(means))
        std_variance = float(np.var(stds))

        # High variance in local statistics may indicate tampering
        # But also varies naturally — this is a heuristic indicator
        variance_score = (mean_variance / max(np.mean(means), 1) ** 2 +
                         std_variance / max(np.mean(stds), 1) ** 2) / 2

        return {
            "consistent": variance_score < 0.15,
            "variance_score": round(float(variance_score), 4),
            "regions_analyzed": len(regions),
            "mean_brightness_variance": round(mean_variance, 2),
            "texture_variance": round(std_variance, 2),
        }

    def _check_metadata(self, image: np.ndarray) -> Dict[str, Any]:
        """
        Check for suspicious image metadata indicators.
        Edited images may have telltale EXIF/metadata signatures.
        """
        # In a real implementation, we'd read EXIF from the original file
        # For this prototype, we check image properties
        h, w = image.shape[:2]
        channels = image.shape[2] if len(image.shape) > 2 else 1

        suspicious_indicators = []

        # Check for unusual dimensions (typical ID scans are specific sizes)
        aspect_ratio = w / max(h, 1)
        if aspect_ratio < 0.5 or aspect_ratio > 3.0:
            suspicious_indicators.append("unusual_aspect_ratio")

        # Check for very low or very high resolution
        total_pixels = h * w
        if total_pixels < 50000:
            suspicious_indicators.append("very_low_resolution")
        elif total_pixels > 20000000:
            suspicious_indicators.append("unusually_high_resolution")

        # Check for uniform edges (possible crop/paste)
        if CV2_AVAILABLE:
            edges = cv2.Canny(image, 50, 150)
            edge_density = np.sum(edges > 0) / edges.size
        else:
            gray = np.mean(image, axis=2).astype(np.uint8) if len(image.shape) > 2 else image
            edge_density = float(np.std(gray)) / 128

        if edge_density < 0.01:
            suspicious_indicators.append("very_few_edges")

        return {
            "dimensions": f"{w}x{h}",
            "channels": channels,
            "aspect_ratio": round(aspect_ratio, 2),
            "edge_density": round(float(edge_density), 4),
            "suspicious_indicators": suspicious_indicators,
            "metadata_clean": len(suspicious_indicators) == 0,
        }

    def _extract_document_fields(self, text: str, doc_type: str) -> Dict[str, Any]:
        """
        Extract structured fields from OCR text based on document type.
        """
        fields = {}

        if doc_type == "aadhaar":
            # Try to find Aadhaar number (XXXX XXXX XXXX pattern)
            aadhaar_match = re.search(r"\d{4}\s?\d{4}\s?\d{4}", text)
            if aadhaar_match:
                fields["aadhaar_number"] = aadhaar_match.group().replace(" ", "")

            # DOB
            dob_match = re.search(r"\d{2}/\d{2}/\d{4}", text)
            if dob_match:
                fields["date_of_birth"] = dob_match.group()

        elif doc_type == "pan":
            # PAN format: 5 letters + 4 digits + 1 letter
            pan_match = re.search(r"[A-Z]{5}\d{4}[A-Z]", text.upper())
            if pan_match:
                fields["pan_number"] = pan_match.group()

        elif doc_type == "passport":
            # Passport number
            passport_match = re.search(r"[A-Z]\d{7}", text.upper())
            if passport_match:
                fields["passport_number"] = passport_match.group()

        # Generic name extraction
        name_patterns = [
            r"Name[:\s]+([A-Za-z\s]+)",
            r"Given Names?[:\s]+([A-Za-z\s]+)",
            r"Surname[:\s]+([A-Za-z\s]+)",
        ]
        for pattern in name_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                fields["name"] = match.group(1).strip()
                break

        return fields

    async def analyze(
        self,
        document_image_base64: str,
        document_type: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Main analysis entry point for the Document Forensics Agent.

        Args:
            document_image_base64: Base64-encoded document image
            document_type: Type of document (aadhaar, pan, passport, etc.)

        Returns:
            Agent verdict with confidence score
        """
        start_time = time.time()

        if not document_image_base64:
            return {
                "agent": "document",
                "verdict": "forged",
                "confidence": 0.0,
                "details": {"error": "No document image provided"},
                "processing_time_ms": round((time.time() - start_time) * 1000, 2),
            }

        try:
            image = base64_to_image(document_image_base64)
        except Exception as e:
            return {
                "agent": "document",
                "verdict": "forged",
                "confidence": 0.0,
                "details": {"error": f"Failed to decode image: {str(e)}"},
                "processing_time_ms": round((time.time() - start_time) * 1000, 2),
            }

        doc_type = document_type or "unknown"

        # 1. OCR text extraction
        ocr_data = self._extract_text_ocr(image)

        # 2. MRZ validation (if applicable)
        mrz_data = self._validate_mrz(ocr_data.get("full_text", ""))

        # 3. Font consistency analysis
        font_data = self._analyze_font_consistency(image)

        # 4. Metadata inspection
        metadata = self._check_metadata(image)

        # 5. Extract structured fields
        extracted_fields = self._extract_document_fields(
            ocr_data.get("full_text", ""), doc_type
        )

        # --- Score computation ---
        scores = []

        # OCR quality score
        ocr_confidence = ocr_data.get("avg_confidence", 0) / 100.0
        ocr_score = min(ocr_confidence, 1.0)
        # Penalize if too many low-confidence words
        low_conf_ratio = ocr_data.get("low_confidence_words", 0) / max(ocr_data.get("word_count", 1), 1)
        ocr_score -= low_conf_ratio * 0.3
        ocr_score = max(0, ocr_score)
        scores.append(("ocr", ocr_score, 0.25))

        # MRZ score
        if mrz_data["mrz_found"]:
            mrz_score = 1.0 if mrz_data["valid"] else 0.2
        else:
            mrz_score = 0.6  # No MRZ is not necessarily bad (Aadhaar has no MRZ)
        scores.append(("mrz", mrz_score, 0.25))

        # Font consistency score
        font_score = 1.0 if font_data["consistent"] else 0.3
        scores.append(("font", font_score, 0.25))

        # Metadata score
        metadata_score = 1.0 if metadata["metadata_clean"] else max(0.3, 1.0 - len(metadata["suspicious_indicators"]) * 0.2)
        scores.append(("metadata", metadata_score, 0.25))

        # Weighted confidence
        confidence = sum(score * weight for _, score, weight in scores)
        confidence = round(max(0, min(1, confidence)), 3)

        # Determine verdict
        verdict = "authentic" if confidence >= 0.55 else "forged"

        processing_time = round((time.time() - start_time) * 1000, 2)

        return {
            "agent": "document",
            "verdict": verdict,
            "confidence": confidence,
            "details": {
                "document_type": doc_type,
                "ocr": {
                    "word_count": ocr_data.get("word_count", 0),
                    "avg_confidence": ocr_data.get("avg_confidence", 0),
                    "ocr_score": round(ocr_score, 3),
                    "ocr_available": ocr_data.get("ocr_available", False),
                },
                "mrz": mrz_data,
                "font_consistency": {
                    "consistent": font_data["consistent"],
                    "variance_score": font_data["variance_score"],
                    "font_score": round(font_score, 3),
                },
                "metadata": metadata,
                "extracted_fields": extracted_fields,
            },
            "processing_time_ms": processing_time,
        }
