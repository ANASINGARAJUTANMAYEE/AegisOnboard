# AegisOnboard System Architecture

## Overview
AegisOnboard is a multi-agent fraud resilience layer designed to sit *inside* an autonomous customer onboarding pipeline. It prevents AI-generated identity fraud (deepfakes, synthetic IDs, camera injection) from bypassing video-KYC systems.

## Process Flow

1. **Session Initialization:** 
   - User begins onboarding.
   - Session Manager generates a unique `session_id`.
   - Liveness Agent generates a dynamic, unpredictable challenge (e.g., "turn head left", "read number 8421").

2. **Capture Phase:**
   - Frontend captures webcam video frames and ID document image.
   - Client collects browser/device fingerprint (canvas hash, WebGL hash, user agent).

3. **Parallel Verification (The Agents):**
   - **Liveness Agent:** Uses MediaPipe face-mesh to detect blinks, head poses, and verifies the user followed the specific dynamic challenge.
   - **Deepfake Agent:** Runs FFT (Fast Fourier Transform) frequency-domain analysis to detect GAN artifacts, and checks frame-to-frame consistency to catch face-swaps.
   - **Document Agent:** Uses OCR and MRZ (Machine Readable Zone) checksum validation to detect forged/synthetic identity documents.
   - **Device Agent:** Analyzes the browser fingerprint and checks for known virtual camera drivers (e.g., OBS Virtual Camera) used in injection attacks.

4. **Orchestration:**
   - All 4 agents return a structured verdict and confidence score.
   - The Orchestrator Agent (LLM-powered) receives all reports.
   - It reasons over the combined evidence. For example: "Liveness passed, but virtual camera detected. This is a camera injection attack."
   - Makes a final risk-adaptive decision: `APPROVE`, `STEP_UP` (ask for another challenge), or `REJECT`.

5. **Audit Trail:**
   - Every event (start, agent verdicts, final decision) is serialized and hashed.
   - `Hash(N) = SHA-256(Hash(N-1) + Event_Data)`
   - This creates an immutable, tamper-evident evidence trail for regulatory defensibility (RBI compliance).
