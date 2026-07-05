import { useState, useCallback, useRef } from 'react';
import Webcam from 'react-webcam';
import { Camera, ShieldCheck, Upload, AlertCircle, RefreshCw, Activity, CreditCard, ChevronRight } from 'lucide-react';
import { motion, AnimatePresence } from 'framer-motion';
import axios from 'axios';

// API Config
const API_BASE = 'http://localhost:8000';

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
      
      // Start liveness capture timer
      setTimeLeft(10); // 10 seconds for challenge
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
      // Collect device fingerprint
      const fp = {
        user_agent: navigator.userAgent,
        canvas_hash: "mock_canvas_hash_123", // In a real app, generate actual canvas fingerprint
        webgl_hash: "mock_webgl_hash_456",
        screen_resolution: `${window.screen.width}x${window.screen.height}`,
        platform: navigator.platform,
        is_virtual_camera: false,
        ip_address: "192.168.1.1",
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
        // Don't change step, stay on webcam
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
                {isProcessing && <div style={{ color: 'var(--accent-primary)', display: 'flex', alignItems: 'center', gap: '0.5rem' }}><RefreshCw className="spin" size={16} /> Processing AI Agents...</div>}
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
                    <h3 className="challenge-text">{challenge.instruction}</h3>
                    {challenge.value && (
                      <div style={{ fontSize: '2rem', fontWeight: 'bold', color: 'var(--accent-primary)', letterSpacing: '4px', margin: '10px 0' }}>
                        {challenge.value}
                      </div>
                    )}
                    <div className="challenge-timer">
                      <div className="timer-fill" style={{ width: `${(timeLeft / 10) * 100}%` }}></div>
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

                <div style={{ marginTop: '2.5rem' }}>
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
