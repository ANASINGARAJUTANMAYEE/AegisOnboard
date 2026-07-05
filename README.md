# AegisOnboard 🛡️

> Built for the **SBI Hackathon @ Global Fintech Fest 2026** — Pillar 01: Customer Acquisition (Agentic AI & Emerging Tech)

---

## What is this?

Banks are moving to fully automated, AI-driven customer onboarding. No branch visits, no paper forms — just open your phone, show your face, upload your ID, and you're done in 3 minutes.

But that same automation has created a massive blind spot.

Deepfake attacks on Indian banks jumped **700% in the last two years**. Fraudsters inject pre-recorded videos through virtual cameras, generate fake Aadhaar cards with image generation tools, and bypass liveness checks that were never designed to handle real-time face-swap software. The RBI flagged it. The Ministry of Home Affairs issued a nationwide advisory in June 2026. The fraud numbers — ₹48,021 crore lost in FY26 alone — speak for themselves.

Most banks still rely on a single liveness SDK from one vendor. One model. One shot. If it fails, the fraud goes through.

**AegisOnboard is the multi-agent trust layer that sits inside the onboarding pipeline and defends it on four fronts simultaneously.**

---

## How it works

Instead of one black-box check, we run four independent specialist agents in **true parallel** (each on its own thread via `asyncio.to_thread`):

| Agent | What it's looking for |
|---|---|
| 🎥 **Liveness Agent** | Face mesh landmarks, blink patterns, head pose — plus a *random dynamic challenge* generated fresh for each session so pre-recorded video can't fake it |
| 🔍 **Deepfake Agent** | Frequency-domain (FFT) analysis — GAN-generated faces leave spectral artifacts that real cameras don't. Also checks frame-to-frame consistency for face-swap discontinuities |
| 📄 **Document Agent** | OCR + MRZ checksum validation + font consistency + EXIF metadata inspection. Catches AI-generated fake Aadhaar/PAN cards |
| 📱 **Device Agent** | Enumerates connected cameras via `mediaDevices.enumerateDevices()` to detect virtual camera drivers (OBS, ManyCam, DroidCam). Also fingerprints the browser using real canvas/WebGL hashes |

An **LLM-powered orchestrator** then reads all four verdicts and reasons over them — not just averaging scores, but thinking through how the signals interact. Then it makes one of three decisions:

- ✅ **Auto-Approve** — low risk, user sails through
- ⚠️ **Step-Up** — medium risk, issue a new random challenge (max 2 attempts, then auto-reject)
- ❌ **Reject** — high risk, flag for human review

Every single event gets written into a **SHA-256 hash-chained audit log**. Tamper with any entry and the chain breaks. When the RBI or a court wants to audit a decision made three years ago, the evidence is mathematically intact.

---

## Quick Start (One Command)

```bash
python start_aegisonboard.py
```

This single script handles everything:
1. Shows the project banner and checks all prerequisites (Python 3.9+, Node.js).
2. Sets up your Python and Node environments safely (cross-platform compatible!).
3. Securely prompts for your Gemini API key if it's missing (it only saves locally to your `.env` file).
4. Runs a quick system diagnostic (fetches your local IPv4/IPv6 and default browser).
5. Boots up both the FastAPI backend and Vite frontend simultaneously.
6. Opens the app in your browser and streams all live logs (from both backend and frontend) straight to your terminal and a local log file for easy debugging.

Press **Ctrl+C** to stop everything cleanly.

---

## The flow

```
User opens onboarding
        ↓
Session created, random liveness challenge generated
        ↓
User captures webcam video + uploads ID document
        ↓
    [Liveness] [Deepfake] [Document] [Device]  ← run in parallel (separate threads)
        ↓
Orchestrator reasons over all four verdicts
        ↓
APPROVE / STEP-UP (max 2 retries) / REJECT + explanation
        ↓
Hash-chained audit entry written
```

---

## Project structure

```
aegisonboard/
├── start_aegisonboard.py            ← Run this. Starts everything.
├── backend/
│   ├── main.py                      # FastAPI app + routes (true async agent dispatch)
│   ├── config.py                    # Risk thresholds, weights, env config
│   ├── agents/
│   │   ├── liveness_agent.py        # MediaPipe face mesh + dynamic challenges
│   │   ├── deepfake_agent.py        # FFT frequency analysis + frame consistency
│   │   ├── document_agent.py        # OCR, MRZ checksum, metadata forensics
│   │   ├── device_agent.py          # Camera enumeration + virtual cam detection
│   │   └── orchestrator_agent.py    # LLM reasoning over all verdicts
│   ├── models/
│   │   ├── risk_scorer.py           # Weighted ensemble scoring (unified polarity)
│   │   └── schemas.py               # Pydantic request/response models
│   ├── services/
│   │   ├── audit_log.py             # SHA-256 hash-chained tamper-evident log
│   │   ├── session_manager.py       # Session lifecycle state machine
│   │   └── notification.py          # Downstream alert stubs
│   ├── db/
│   │   ├── database.py              # SQLAlchemy setup
│   │   └── models_db.py             # ORM table definitions
│   └── utils/
│       ├── image_utils.py           # Frame preprocessing helpers
│       └── crypto_utils.py          # SHA-256 helpers for audit chain
├── frontend/
│   └── src/
│       ├── App.jsx                  # React app — real fingerprinting, live timer, webcam
│       └── index.css                # Dark mode glassmorphism styling
├── data/
│   ├── synthetic_generator.py       # Generates mock onboarding sessions for testing
│   └── sample_documents/            # Test fixture images
├── tests/
│   └── test_risk_scorer.py          # Unit tests matching real agent conventions
├── docs/
│   ├── architecture.md              # Full system walkthrough
│   └── demo_script.md               # Stage demo flow (3-minute pitch)
├── requirements.txt
└── .env.example
```

---

## Tech stack

- **Backend:** Python 3.11 + FastAPI (async with `asyncio.to_thread` for true agent parallelism)
- **Liveness:** OpenCV + MediaPipe face mesh (graceful fallback if unavailable)
- **Deepfake detection:** SciPy FFT + NumPy (lightweight — runs in <1s, no GPU needed)
- **Document forensics:** Tesseract OCR + Pillow
- **Device fingerprinting:** Real canvas/WebGL hashing + `enumerateDevices()` camera label scanning
- **Orchestration:** Google Gemini 1.5 Flash API (with deterministic fallback)
- **Risk scoring:** Unified polarity scorer (`risk = 1 - confidence` for all verdicts)
- **Database:** SQLite (dev) → PostgreSQL (prod)
- **Audit trail:** SHA-256 hash chaining via Python `hashlib`
- **Frontend:** React 19 + Vite + Framer Motion + react-webcam

---

## Running manually (if you prefer)

### 1. Clone and set up

```bash
git clone https://github.com/ANASINGARAJUTANMAYEE/AegisOnboard.git
cd AegisOnboard

pip install -r requirements.txt

cp .env.example .env
# Open .env and add your Gemini API key
```

### 2. Start the API

```bash
uvicorn backend.main:app --reload
```

API at `http://localhost:8000` — Swagger docs at `http://localhost:8000/docs`

### 3. Start the frontend

```bash
cd frontend
npm install
npm run dev
```

Frontend at `http://localhost:5173`

### 4. Try it out

Upload any ID image, allow webcam access, follow the on-screen challenge. You'll see all four agents run and get a verdict with the audit hash at the bottom.

---

## API endpoints

| Method | Endpoint | What it does |
|---|---|---|
| `GET` | `/health` | Check all agents are loaded |
| `POST` | `/session/start` | Create session, get liveness challenge |
| `POST` | `/session/verify` | Submit webcam frames + document + device data, get verdict |
| `GET` | `/session/{id}/audit` | Retrieve and verify the hash chain for a session |

---

## Environment variables

```env
GEMINI_API_KEY=your_key_here        # Required for LLM orchestration
APPROVE_THRESHOLD=0.30              # Sessions below this risk are auto-approved
REJECT_THRESHOLD=0.70               # Sessions above this are rejected
MAX_STEPUP_ATTEMPTS=2               # Max re-challenges before auto-reject
DATABASE_URL=sqlite:///./aegisonboard.db
```

---

## Why this matters

The RBI has V-CIP (Video-based Customer Identification Process) approved as equivalent to in-person KYC. Banks are racing to deploy it. But "V-CIP" assumes a bank officer is on the call — not a fully autonomous system.

When the system is running the onboarding, there's no human to notice that something looks off. AegisOnboard fills that gap — the automated second opinion that checks the signals a human officer would've caught.

---

## Hackathon context

**Event:** SBI Hackathon @ Global Fintech Fest 2026
**Pillar:** 01 — Customer Acquisition
**Theme:** Agentic AI & Emerging Tech
**Problem framing:** Banks can't scale autonomous acquisition if the onboarding front door is vulnerable to synthetic identity fraud. AegisOnboard is the trust layer that makes autonomous onboarding safe to deploy at scale.

---

## Authors

**Tanmayee Anasingaraju & Himanshu Yadav**
National Forensic Science University, Tripura Campus

---

*If you're a bank, NBFC, or fintech thinking about this problem — feel free to reach out.*
