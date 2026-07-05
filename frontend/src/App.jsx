import { useState, useCallback, useRef, useEffect } from 'react';
import Webcam from 'react-webcam';
import { Camera, ShieldCheck, Upload, AlertCircle, RefreshCw, Activity, CreditCard, ChevronRight } from 'lucide-react';
import { motion, AnimatePresence } from 'framer-motion';
import axios from 'axios';

// API Config
const API_BASE = 'http://localhost:8000';

// ─── Fingerprinting Utilities ───────────────────────────────────────

/**
 * Generate a real canvas fingerprint hash.
 * Draws text and shapes to a hidden canvas, then hashes the pixel data.
 */
function generateCanvasHash() {
  try {
    const canvas = document.createElement('canvas');
    canvas.width = 200;
    canvas.height = 50;
    const ctx = canvas.getContext('2d');
    ctx.textBaseline = 'top';
    ctx.font = '14px Arial';
    ctx.fillStyle = '#f60';
    ctx.fillRect(125, 1, 62, 20);
    ctx.fillStyle = '#069';
    ctx.fillText('AegisOnboard FP', 2, 15);
    ctx.fillStyle = 'rgba(102, 204, 0, 0.7)';
    ctx.fillText('AegisOnboard FP', 4, 17);
    // Simple hash of the data URL
    const dataUrl = canvas.toDataURL();
    let hash = 0;
    for (let i = 0; i < dataUrl.length; i++) {
      const char = dataUrl.charCodeAt(i);
      hash = ((hash << 5) - hash) + char;
      hash |= 0;
    }
    return Math.abs(hash).toString(16);
  } catch {
    return 'canvas_blocked';
  }
}

/**
 * Generate a WebGL fingerprint hash from renderer info.
 */
function generateWebGLHash() {
  try {
    const canvas = document.createElement('canvas');
    const gl = canvas.getContext('webgl') || canvas.getContext('experimental-webgl');
    if (!gl) return 'webgl_unavailable';
    const debugInfo = gl.getExtension('WEBGL_debug_renderer_info');
    const renderer = debugInfo ? gl.getParameter(debugInfo.UNMASKED_RENDERER_WEBGL) : 'unknown';
    const vendor = debugInfo ? gl.getParameter(debugInfo.UNMASKED_VENDOR_WEBGL) : 'unknown';
    const combined = `${renderer}:${vendor}`;
    let hash = 0;
    for (let i = 0; i < combined.length; i++) {
      hash = ((hash << 5) - hash) + combined.charCodeAt(i);
      hash |= 0;
    }
    return Math.abs(hash).toString(16);
  } catch {
    return 'webgl_blocked';
  }
}

/**
 * Enumerate connected media devices and return camera labels.
 * This is the CORRECT way to detect virtual cameras — their names
 * (like "OBS Virtual Camera") appear in the device label list,
 * NOT in navigator.userAgent.
 */
async function getCameraLabels() {
  try {
    const devices = await navigator.mediaDevices.enumerateDevices();
    const videoDevices = devices.filter(d => d.kind === 'videoinput');
    return videoDevices.map(d => d.label || 'unnamed_camera');
  } catch {
    return [];
  }
}

/**
 * Check if any connected camera looks like a virtual camera.
 * Scans device labels for known virtual camera signatures.
 */
function checkVirtualCamera(labels) {
  const signatures = [
    'obs virtual', 'obs-camera', 'manycam', 'snap camera',
    'snapcamera', 'xsplit', 'droidcam', 'iriun', 'epoccam',
    'virtual cam', 'fake', 'dummy', 'screen capture'
  ];
  for (const label of labels) {
    const lower = label.toLowerCase();
    for (const sig of signatures) {
      if (lower.includes(sig)) return true;
    }
  }
  return false;
}

// ─── Main App ───────────────────────────────────────────────────────

function App() {
  const [step, setStep] = useState(1);
  const [sessionId, setSessionId] = useState(null);
  const [documentType, setDocumentType] = useState('aadhaar');
  const [documentImage, setDocumentImage] = useState(null);
  const [challenge, setChallenge] = useState(null);
  const [verdictData, setVerdictData] = useState(null);
  const [isProcessing, setIsProcessing] = useState(false);

  const webcamRef = useRef(null);
  const [capturedFrames, setCapturedFrames] = useState([]);
  const frameIntervalRef = useRef(null);
  const [timeLeft, setTimeLeft] = useState(0);

  // ─── Bug 6 Fix: Countdown timer that actually ticks down ──────
  useEffect(() => {
    if (step !== 2 || timeLeft <= 0) return;

    const interval = setInterval(() => {
      setTimeLeft(prev => {
        if (prev <= 1) {
          clearInterval(interval);
          return 0;
        }
        return prev - 1;
      });
    }, 1000);

    return () => clearInterval(interval);
  }, [step, timeLeft]);

  // Step 1: Start Session & Upload Document
  const handleStartSession = async () => {
    if (!documentImage) {
      alert("Please upload an identity document first.");
      return;
    }

    setIsProcessing(true);
    try {
      const response = await axios.post(`${API_BASE}/session/start`, {
        applicant_name: "Demo User",
        metadata: { client: "web" }
      });

      setSessionId(response.data.session_id);
      setChallenge(response.data.challenge);
      setStep(2);

      // Start the countdown timer
      setTimeLeft(10);
    } catch (error) {
      console.error("Failed to start session:", error);
      alert("Backend API is not running. Please start the FastAPI server.");
    } finally {
      setIsProcessing(false);
    }
  };

  const handleDocumentUpload = (e) => {
    const file = e.target.files[0];
    if (file) {
      const reader = new FileReader();
      reader.onloadend = () => {
        setDocumentImage(reader.result);
      };
      reader.readAsDataURL(file);
    }
  };

  // Step 2: Liveness Challenge & Verification
  const startCapturing = useCallback(() => {
    if (frameIntervalRef.current) return;

    setCapturedFrames([]);

    // Capture a frame every 300ms for 5 seconds
    let captures = [];
    frameIntervalRef.current = setInterval(() => {
      if (webcamRef.current) {
        const imageSrc = webcamRef.current.getScreenshot();
        if (imageSrc) {
          captures.push(imageSrc);
          setCapturedFrames([...captures]);
        }
      }
    }, 300);

    // Stop and submit after 5 seconds
    setTimeout(() => {
      stopCapturingAndSubmit(captures);
    }, 5000);
  }, [webcamRef]);

  const stopCapturingAndSubmit = async (frames) => {
    if (frameIntervalRef.current) {
      clearInterval(frameIntervalRef.current);
      frameIntervalRef.current = null;
    }

    if (frames.length === 0) return;

    setIsProcessing(true);
    try {
      // ─── Bug 4 Fix: Real device fingerprinting ──────────────
      // Generate actual canvas and WebGL fingerprints (not mocked)
      const canvasHash = generateCanvasHash();
      const webglHash = generateWebGLHash();

      // Enumerate real camera devices and check for virtual cameras
      // Camera names like "OBS Virtual Camera" appear here, not in userAgent
      const cameraLabels = await getCameraLabels();
      const isVirtual = checkVirtualCamera(cameraLabels);

      const fp = {
        user_agent: navigator.userAgent,
        canvas_hash: canvasHash,
        webgl_hash: webglHash,
        screen_resolution: `${window.screen.width}x${window.screen.height}`,
        platform: navigator.platform,
        is_virtual_camera: isVirtual,
        camera_labels: cameraLabels,
        ip_address: "192.168.1.1",  // Server would determine real IP
        timezone: Intl.DateTimeFormat().resolvedOptions().timeZone
      };

      const response = await axios.post(`${API_BASE}/session/verify`, {
        session_id: sessionId,
        video_frames_base64: frames,
        document_image_base64: documentImage,
        document_type: documentType,
        device_fingerprint: fp,
        challenge_response: { challenge_type: challenge?.challenge_type }
      });

      setVerdictData(response.data);
      if (response.data.decision === 'step_up' && response.data.step_up_challenge) {
        setChallenge(response.data.step_up_challenge);
        setTimeLeft(10);  // Reset timer for new challenge
        // Stay on webcam step
      } else {
        setStep(3);
      }
    } catch (error) {
      console.error("Verification failed:", error);
      alert("Verification failed. Check console.");
    } finally {
      setIsProcessing(false);
    }
  };

  // Reset demo
  const resetDemo = () => {
    setStep(1);
    setSessionId(null);
    setDocumentImage(null);
    setChallenge(null);
    setVerdictData(null);
    setCapturedFrames([]);
    setTimeLeft(0);
  };

  return (
    <div className="app-container">
      <header className="header">
        <div className="logo">
          <ShieldCheck className="logo-icon" size={32} />
          <span>AegisOnboard</span>
        </div>
        <div style={{ color: 'var(--text-secondary)', fontSize: '0.9rem' }}>
          Agentic Fraud-Resilience Layer
        </div>
      </header>

      <div className="stepper">
        <div className={`step ${step >= 1 ? 'active' : ''}`}>
          <div className="step-number">1</div> Document
        </div>
        <div className={`step ${step >= 2 ? 'active' : ''}`}>
          <div className="step-number">2</div> Liveness
        </div>
        <div className={`step ${step >= 3 ? 'active' : ''}`}>
          <div className="step-number">3</div> Verdict
        </div>
      </div>

      <main className="main-content">
        <AnimatePresence mode="wait">

          {/* STEP 1: DOCUMENT UPLOAD */}
          {step === 1 && (
            <motion.div
              key="step1"
              initial={{ opacity: 0, x: 20 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: -20 }}
              className="glass-panel step-container"
              style={{ padding: '2rem' }}
            >
              <h2>Upload Identity Document</h2>
              <p>Upload a clear photo of your ID for forensic analysis.</p>

              <div style={{ marginBottom: '1.5rem' }}>
                <label style={{ display: 'block', marginBottom: '0.5rem', color: 'var(--text-secondary)' }}>Document Type</label>
                <select
                  value={documentType}
                  onChange={(e) => setDocumentType(e.target.value)}
                  style={{
                    width: '100%', padding: '0.75rem', borderRadius: '8px',
                    background: 'rgba(255,255,255,0.05)', color: 'white', border: '1px solid var(--border)'
                  }}
                >
                  <option value="aadhaar">Aadhaar Card</option>
                  <option value="pan">PAN Card</option>
                  <option value="passport">Passport</option>
                </select>
              </div>

              <div
                className={`upload-area ${documentImage ? 'active' : ''}`}
                onClick={() => document.getElementById('file-upload').click()}
              >
                {documentImage ? (
                  <div style={{ width: '100%', height: '200px', overflow: 'hidden', borderRadius: '8px' }}>
                    <img src={documentImage} alt="Document preview" style={{ width: '100%', height: '100%', objectFit: 'cover' }} />
                  </div>
                ) : (
                  <>
                    <div className="upload-icon"><Upload size={32} /></div>
                    <div>
                      <h4 style={{ margin: 0, color: 'white' }}>Click to upload</h4>
                      <p style={{ margin: 0, fontSize: '0.85rem' }}>JPEG or PNG, max 5MB</p>
                    </div>
                  </>
                )}
                <input
                  id="file-upload"
                  type="file"
                  accept="image/jpeg, image/png"
                  style={{ display: 'none' }}
                  onChange={handleDocumentUpload}
                />
              </div>

              <div style={{ marginTop: '2rem', display: 'flex', justifyContent: 'flex-end' }}>
                <button
                  className="btn btn-primary"
                  onClick={handleStartSession}
                  disabled={!documentImage || isProcessing}
                >
                  {isProcessing ? 'Starting Session...' : 'Continue'} <ChevronRight size={18} />
                </button>
              </div>
            </motion.div>
          )}

          {/* STEP 2: WEBCAM LIVENESS */}
          {step === 2 && (
            <motion.div
              key="step2"
              initial={{ opacity: 0, x: 20 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: -20 }}
              className="glass-panel step-container"
              style={{ padding: '1.5rem', width: '100%', maxWidth: '800px' }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' }}>
                <h2 style={{ margin: 0 }}>Liveness Verification</h2>
                {isProcessing && <div style={{ color: 'var(--accent-primary)', display: 'flex', alignItems: 'center', gap: '0.5rem' }}><RefreshCw className="spin" size={16} /> Analyzing...</div>}
              </div>

              <div className="webcam-container" style={{ height: '450px' }}>
                <Webcam
                  audio={false}
                  ref={webcamRef}
                  screenshotFormat="image/jpeg"
                  videoConstraints={{ facingMode: "user" }}
                  className="webcam-video"
                  onUserMedia={() => {
                    // Start capture shortly after webcam loads
                    setTimeout(startCapturing, 1000);
                  }}
                />

                {challenge && !isProcessing && (
                  <div className="challenge-overlay">
                    <h3 className="challenge-text">
                      {challenge.challenge_instruction || challenge.instruction}
                    </h3>
                    {(challenge.challenge_value || challenge.value) && (
                      <div style={{ fontSize: '2rem', fontWeight: 'bold', color: 'var(--accent-primary)', letterSpacing: '4px', margin: '10px 0' }}>
                        {challenge.challenge_value || challenge.value}
                      </div>
                    )}
                    <div className="challenge-timer">
                      <div
                        className="timer-fill"
                        style={{
                          width: `${(timeLeft / 10) * 100}%`,
                          transition: 'width 1s linear'
                        }}
                      ></div>
                    </div>
                    <div style={{ marginTop: '0.5rem', fontSize: '0.8rem', color: 'rgba(255,255,255,0.6)' }}>
                      {timeLeft}s remaining
                    </div>
                  </div>
                )}
              </div>
            </motion.div>
          )}

          {/* STEP 3: VERDICT */}
          {step === 3 && verdictData && (
            <motion.div
              key="step3"
              initial={{ opacity: 0, scale: 0.95 }}
              animate={{ opacity: 1, scale: 1 }}
              className="glass-panel step-container"
              style={{ padding: '0' }}
            >
              <div className="verdict-card">
                <div className={`verdict-icon icon-${verdictData.decision.replace('_', '')}`}>
                  {verdictData.decision === 'approve' && <ShieldCheck size={40} />}
                  {verdictData.decision === 'step_up' && <AlertCircle size={40} />}
                  {verdictData.decision === 'reject' && <Activity size={40} />}
                </div>

                <h1 style={{
                  color: verdictData.decision === 'approve' ? 'var(--success)' :
                    verdictData.decision === 'reject' ? 'var(--danger)' : 'var(--warning)'
                }}>
                  {verdictData.decision === 'approve' ? 'Approved' :
                    verdictData.decision === 'reject' ? 'Rejected' : 'Manual Review Required'}
                </h1>

                <p style={{ fontSize: '1.1rem', maxWidth: '80%', margin: '0 auto' }}>
                  {verdictData.explanation}
                </p>

                <div className="risk-gauge-container">
                  <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                    <span>Combined Risk Score</span>
                    <span style={{ fontWeight: 'bold', color: verdictData.risk_score > 0.7 ? 'var(--danger)' : 'white' }}>
                      {(verdictData.risk_score * 100).toFixed(1)}%
                    </span>
                  </div>
                  <div className="risk-bar-bg">
                    <div
                      className="risk-bar-fill"
                      style={{
                        width: `${verdictData.risk_score * 100}%`,
                        background: verdictData.risk_score > 0.7 ? 'var(--danger)' :
                          verdictData.risk_score > 0.3 ? 'var(--warning)' : 'var(--success)'
                      }}
                    ></div>
                  </div>
                </div>

                <div className="verdict-details">
                  <h4 style={{ marginBottom: '1rem', color: 'var(--text-secondary)' }}>Agent Diagnostics</h4>

                  {verdictData.agent_verdicts.map((agent, idx) => {
                    const isPass = ['pass', 'real', 'authentic', 'clean'].includes(agent.verdict);
                    return (
                      <div key={idx} className="verdict-agent">
                        <div className="agent-name">
                          {agent.agent === 'liveness' && <Camera size={16} />}
                          {agent.agent === 'deepfake' && <Activity size={16} />}
                          {agent.agent === 'document' && <CreditCard size={16} />}
                          {agent.agent === 'device' && <ShieldCheck size={16} />}
                          <span style={{ textTransform: 'capitalize' }}>{agent.agent} Agent</span>
                        </div>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
                          <span style={{ fontSize: '0.85rem', color: 'var(--text-secondary)' }}>
                            Conf: {(agent.confidence * 100).toFixed(0)}%
                          </span>
                          <span className={`agent-status ${isPass ? 'pass' : 'fail'}`} style={{ fontWeight: '600', textTransform: 'uppercase', fontSize: '0.85rem' }}>
                            {agent.verdict}
                          </span>
                        </div>
                      </div>
                    );
                  })}
                </div>

                <div style={{ marginTop: '2rem', textAlign: 'left', background: 'rgba(0,0,0,0.5)', padding: '1rem', borderRadius: '8px', fontSize: '0.8rem' }}>
                  <div style={{ color: 'var(--text-secondary)', marginBottom: '0.25rem' }}>Immutable Audit Hash:</div>
                  <code style={{ color: 'var(--accent-primary)', wordBreak: 'break-all' }}>{verdictData.audit_hash}</code>
                </div>

                <div style={{ marginTop: '1rem', fontSize: '0.75rem', color: 'var(--text-secondary)' }}>
                  Total processing time: {verdictData.processing_time_ms}ms
                </div>

                <div style={{ marginTop: '2rem' }}>
                  <button className="btn btn-secondary" onClick={resetDemo}>
                    Start New Session
                  </button>
                </div>
              </div>
            </motion.div>
          )}

        </AnimatePresence>
      </main>

      <style>{`
        .spin { animation: spin 2s linear infinite; }
        @keyframes spin { 100% { transform: rotate(360deg); } }
      `}</style>
    </div>
  );
}

export default App;
