# AegisOnboard Demo Script (3 Minutes)

**Setup:**
- Backend running (`uvicorn backend.main:app`)
- Frontend running (`npm run dev`)
- Mock documents ready on desktop

---

### Step 1: The Problem Setup (0:30)
*Pitch:* "Banks are automating onboarding with agentic AI. But that autonomy is being exploited. Deepfake attacks on Indian banks surged 700% last year. Current defenses use a single black-box liveness check. We built AegisOnboard: a multi-agent trust layer that makes autonomous onboarding safe."

### Step 2: The Genuine User Flow (1:00)
*Action:* Open frontend. Upload genuine mock Aadhaar. Start session.
*Action:* Look into webcam, follow the dynamic prompt on screen (e.g., "Turn head left").
*Pitch:* "AegisOnboard generates a dynamic, unpredictable challenge. Because it's generated live, a pre-recorded deepfake cannot anticipate it. Behind the scenes, 4 agents are running in parallel: Liveness, Deepfake, Document, and Device integrity."
*Result:* Screen shows **APPROVED**.

### Step 3: The Deepfake/Injection Attack (1:00)
*Action:* Open a new session. 
*Explain:* "Now imagine I'm a fraudster. I've bypassed the camera feed using a virtual camera and I'm injecting a high-quality deepfake video."
*Action:* (If you have OBS installed, select OBS Virtual Camera in browser. Or just explain the simulation).
*Result:* The backend Device Agent flags the virtual camera driver. The Orchestrator immediately overrides the liveness score and outputs **REJECTED**.
*Pitch:* "Notice what happened. The face looked real, but our multi-agent system caught the infrastructure attack. A standard liveness check would have passed this."

### Step 4: The Audit Trail & Conclusion (0:30)
*Action:* Point to the "Immutable Audit Hash" on the verdict screen.
*Pitch:* "Every decision is hash-chained. If RBI or a court audits this decision in 3 years, the bank has a mathematically provable evidence trail of exactly why this user was approved or rejected. AegisOnboard lets banks run Agentic Acquisition confidently at scale."
