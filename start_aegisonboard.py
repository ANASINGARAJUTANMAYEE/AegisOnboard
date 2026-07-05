"""
AegisOnboard — Unified Launcher
================================
This is the ONLY file you need to run. It handles:
  1. Displaying project information
  2. Installing all required Python packages from requirements.txt
  3. Starting the FastAPI backend server
  4. Starting the Vite frontend dev server
  5. Opening the browser automatically

Usage:
    python start_aegisonboard.py

Author: Tanmayee Anasingaraju & Himanshu Yadav
"""

import os
import sys
import time
import signal
import subprocess
import webbrowser
import shutil
import threading
import socket
import datetime
from pathlib import Path

# ──────────────────────────────────────────────────────────
# Project root is the directory where this script lives
# ──────────────────────────────────────────────────────────
PROJECT_ROOT = Path(__file__).parent.resolve()
BACKEND_DIR = PROJECT_ROOT / "backend"
FRONTEND_DIR = PROJECT_ROOT / "frontend"
REQUIREMENTS_FILE = PROJECT_ROOT / "requirements.txt"

# Port configuration
BACKEND_PORT = 8000
FRONTEND_PORT = 5173

# Track child processes for clean shutdown
processes = []


# ──────────────────────────────────────────────────────────
# Terminal colors (works on Windows 10+ and all Unix terminals)
# ──────────────────────────────────────────────────────────
class Colors:
    """ANSI color codes for terminal output."""
    HEADER = "\033[95m"
    BLUE = "\033[94m"
    CYAN = "\033[96m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    RED = "\033[91m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    RESET = "\033[0m"


def enable_windows_ansi():
    """Enable ANSI escape codes on Windows terminals."""
    if sys.platform == "win32":
        os.system("")  # Triggers Windows to enable VT100 processing


def print_banner():
    """Display the project banner with all relevant hackathon information."""

    banner = f"""
{Colors.CYAN}{Colors.BOLD}
    ╔══════════════════════════════════════════════════════════════╗
    ║                                                              ║
    ║      █████╗ ███████╗ ██████╗ ██╗███████╗                     ║
    ║     ██╔══██╗██╔════╝██╔════╝ ██║██╔════╝                     ║
    ║     ███████║█████╗  ██║  ███╗██║███████╗                     ║
    ║     ██╔══██║██╔══╝  ██║   ██║██║╚════██║                     ║
    ║     ██║  ██║███████╗╚██████╔╝██║███████║                     ║
    ║     ╚═╝  ╚═╝╚══════╝ ╚═════╝ ╚═╝╚══════╝                     ║
    ║                                                              ║
    ║     ██████╗ ███╗   ██╗██████╗  ██████╗  █████╗ ██████╗ ██████╗║
    ║    ██╔═══██╗████╗  ██║██╔══██╗██╔═══██╗██╔══██╗██╔══██╗██╔══██║
    ║    ██║   ██║██╔██╗ ██║██████╔╝██║   ██║███████║██████╔╝██║  ██║
    ║    ██║   ██║██║╚██╗██║██╔══██╗██║   ██║██╔══██║██╔══██╗██║  ██║
    ║    ╚██████╔╝██║ ╚████║██████╔╝╚██████╔╝██║  ██║██║  ██╗██████╔║
    ║     ╚═════╝ ╚═╝  ╚═══╝╚═════╝  ╚═════╝ ╚═╝  ╚═╝╚═╝  ╚═╝╚═════╝║
    ║                                                              ║
    ╚══════════════════════════════════════════════════════════════╝
{Colors.RESET}
{Colors.BOLD}    AegisOnboard — Agentic Fraud-Resilience Layer{Colors.RESET}
{Colors.DIM}    Multi-Agent Deepfake & Synthetic-Identity Defense for Onboarding{Colors.RESET}

    ┌────────────────────────────────────────────────────────┐
    │  {Colors.YELLOW}Project:{Colors.RESET}      AegisOnboard                           │
    │  {Colors.YELLOW}Theme:{Colors.RESET}        Pillar 01 — Customer Acquisition       │
    │                 Agentic AI & Emerging Tech              │
    │  {Colors.YELLOW}Hackathon:{Colors.RESET}    SBI Hackathon @ Global Fintech Fest 2026│
    │  {Colors.YELLOW}Developer:{Colors.RESET}    Tanmayee Anasingaraju & Himanshu Yadav  │
    │  {Colors.YELLOW}Institution:{Colors.RESET}  National Forensic Science University,   │
    │                Tripura Campus                          │
    └────────────────────────────────────────────────────────┘
"""
    print(banner)


def print_step(step_number, total, message):
    """Print a formatted step indicator."""
    print(f"\n  {Colors.CYAN}[{step_number}/{total}]{Colors.RESET} {Colors.BOLD}{message}{Colors.RESET}")
    print(f"  {'─' * 50}")


def print_success(message):
    """Print a success message."""
    print(f"  {Colors.GREEN}✓{Colors.RESET} {message}")


def print_warning(message):
    """Print a warning message."""
    print(f"  {Colors.YELLOW}⚠{Colors.RESET} {message}")


def print_error(message):
    """Print an error message."""
    print(f"  {Colors.RED}✗{Colors.RESET} {message}")


def print_info(message):
    """Print an informational message."""
    print(f"  {Colors.DIM}→{Colors.RESET} {message}")


# ──────────────────────────────────────────────────────────
# Step 1: Check prerequisites
# ──────────────────────────────────────────────────────────
def check_prerequisites():
    """Verify that Python and Node.js are available on the system."""

    print_step(1, 5, "Checking prerequisites")

    # Check Python version
    python_version = sys.version_info
    if python_version.major < 3 or (python_version.major == 3 and python_version.minor < 9):
        print_error(f"Python 3.9+ is required. You have {sys.version}")
        sys.exit(1)
    print_success(f"Python {python_version.major}.{python_version.minor}.{python_version.micro}")

    # Check Node.js
    node_path = shutil.which("node")
    if not node_path:
        print_error("Node.js is not installed or not in PATH.")
        print_info("Download it from https://nodejs.org/")
        sys.exit(1)

    try:
        node_version = subprocess.check_output(
            ["node", "--version"], stderr=subprocess.DEVNULL
        ).decode().strip()
        print_success(f"Node.js {node_version}")
    except Exception:
        print_error("Could not determine Node.js version.")
        sys.exit(1)

    # Check npm
    npm_path = shutil.which("npm")
    if not npm_path:
        print_error("npm is not installed or not in PATH.")
        sys.exit(1)

    try:
        npm_version = subprocess.check_output(
            ["npm", "--version"], stderr=subprocess.DEVNULL, shell=(sys.platform == "win32")
        ).decode().strip()
        print_success(f"npm {npm_version}")
    except Exception:
        print_warning("npm found but could not determine version.")

    print_success("All prerequisites satisfied.")


# ──────────────────────────────────────────────────────────
# Step 2: Install Python dependencies
# ──────────────────────────────────────────────────────────
def install_python_dependencies():
    """
    Ask the user if they want to install Python dependencies
    from requirements.txt, then install them using pip.
    """

    print_step(2, 5, "Python dependencies")

    if not REQUIREMENTS_FILE.exists():
        print_error(f"requirements.txt not found at {REQUIREMENTS_FILE}")
        sys.exit(1)

    # Show what will be installed
    with open(REQUIREMENTS_FILE, "r") as f:
        packages = [
            line.strip()
            for line in f
            if line.strip() and not line.startswith("#")
        ]

    print_info(f"Found {len(packages)} packages in requirements.txt:")
    for pkg in packages:
        print(f"      {Colors.DIM}• {pkg}{Colors.RESET}")

    # Ask user
    print()
    choice = input(
        f"  {Colors.YELLOW}Install these packages now? [Y/n]: {Colors.RESET}"
    ).strip().lower()

    if choice in ("", "y", "yes"):
        print_info("Installing packages (this may take a minute)...")
        try:
            result = subprocess.run(
                [sys.executable, "-m", "pip", "install", "-r", str(REQUIREMENTS_FILE)],
                capture_output=True,
                text=True,
                cwd=str(PROJECT_ROOT),
            )
            if result.returncode == 0:
                print_success("All Python packages installed successfully.")
            else:
                print_error("pip install failed. Output:")
                print(result.stderr[-500:] if result.stderr else "No error output.")
                print_warning("Continuing anyway — some packages may already be installed.")
        except Exception as e:
            print_error(f"Failed to run pip: {e}")
            sys.exit(1)
    else:
        print_warning("Skipped. Make sure dependencies are already installed.")


# ──────────────────────────────────────────────────────────
# Step 3: Install frontend dependencies
# ──────────────────────────────────────────────────────────
def install_frontend_dependencies():
    """
    Check if node_modules exists in the frontend directory.
    If not, run npm install to download all frontend packages.
    """

    print_step(3, 5, "Frontend dependencies")

    node_modules = FRONTEND_DIR / "node_modules"

    if node_modules.exists() and any(node_modules.iterdir()):
        print_success("node_modules already exists. Skipping npm install.")
        return

    print_info("Installing frontend packages with npm...")
    try:
        result = subprocess.run(
            ["npm", "install"],
            cwd=str(FRONTEND_DIR),
            capture_output=True,
            text=True,
            shell=(sys.platform == "win32"),
        )
        if result.returncode == 0:
            print_success("Frontend packages installed successfully.")
        else:
            print_error("npm install failed:")
            print(result.stderr[-500:] if result.stderr else "No error output.")
            sys.exit(1)
    except Exception as e:
        print_error(f"Failed to run npm install: {e}")
        sys.exit(1)


# ──────────────────────────────────────────────────────────
# Step 4: Create/Verify .env file
# ──────────────────────────────────────────────────────────
def setup_env_file():
    """
    Ensure .env exists and has a valid Gemini API key.
    Prompts the user if the key is missing or default.
    """
    print_step(4, 6, "Environment Variables")

    env_file = PROJECT_ROOT / ".env"
    env_example = PROJECT_ROOT / ".env.example"

    if not env_file.exists():
        if env_example.exists():
            shutil.copy(str(env_example), str(env_file))
            print_success("Created .env from .env.example")
        else:
            print_warning("No .env.example found. Creating minimal .env...")
            with open(env_file, "w") as f:
                f.write("GEMINI_API_KEY=\nAPPROVE_THRESHOLD=0.3\nREJECT_THRESHOLD=0.7\n")

    with open(env_file, "r") as f:
        content = f.read()

    needs_key = False
    if "GEMINI_API_KEY=" not in content:
        content += "\nGEMINI_API_KEY=\n"
        needs_key = True
    elif "your_gemini_api_key_here" in content or "GEMINI_API_KEY=\n" in content or content.endswith("GEMINI_API_KEY="):
        needs_key = True

    if needs_key:
        print()
        print(f"  {Colors.CYAN}ℹ Your Gemini API key will be saved locally on your system only.{Colors.RESET}")
        api_key = input(
            f"  {Colors.YELLOW}Enter your Gemini API key (or press Enter to skip): {Colors.RESET}"
        ).strip()
        
        if api_key:
            import re
            content = re.sub(r'GEMINI_API_KEY=.*', f'GEMINI_API_KEY={api_key}', content)
            with open(env_file, "w") as f:
                f.write(content)
            print_success("Gemini API key securely saved to .env")
        else:
            print_warning(
                "No API key provided. System will use deterministic fallback."
            )
    else:
        print_success("API key is already configured.")


# ──────────────────────────────────────────────────────────
# Step 5: System Diagnostics
# ──────────────────────────────────────────────────────────
def get_system_info():
    """Fetches local IP addresses and default browser info."""
    print_step(5, 6, "System Diagnostics")
    
    hostname = socket.gethostname()
    try:
        ipv4 = socket.gethostbyname(hostname)
        print_info(f"Local IPv4 Address: {ipv4}")
    except Exception:
        print_info("Local IPv4 Address: Unknown")
        
    try:
        addr_infos = socket.getaddrinfo(hostname, None, socket.AF_INET6)
        ipv6_addrs = [info[4][0] for info in addr_infos if info[4][0] != '::1']
        if ipv6_addrs:
            print_info(f"Local IPv6 Address: {ipv6_addrs[0]}")
        else:
            print_info("Local IPv6 Address: None")
    except Exception:
        print_info("Local IPv6 Address: Unknown")

    try:
        browser = webbrowser.get()
        browser_name = getattr(browser, 'name', type(browser).__name__)
        print_info(f"Default Browser: {browser_name}")
    except Exception:
        print_info("Default Browser: Unknown")

# ──────────────────────────────────────────────────────────
# Step 6: Launch servers
# ──────────────────────────────────────────────────────────
def launch_backend():
    """
    Start the FastAPI backend using uvicorn.
    Runs as a subprocess so we can manage it cleanly.
    """

    print_info(f"Starting backend on http://localhost:{BACKEND_PORT} ...")

    # Use sys.executable to ensure we use the same Python that ran this script
    proc = subprocess.Popen(
        [
            sys.executable, "-m", "uvicorn",
            "backend.main:app",
            "--host", "0.0.0.0",
            "--port", str(BACKEND_PORT),
            "--reload",
        ],
        cwd=str(PROJECT_ROOT),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )

    processes.append(("Backend", proc))
    return proc


def launch_frontend():
    """
    Start the Vite frontend dev server.
    Runs as a subprocess so we can manage it cleanly.
    """

    print_info(f"Starting frontend on http://localhost:{FRONTEND_PORT} ...")

    proc = subprocess.Popen(
        ["npm", "run", "dev"],
        cwd=str(FRONTEND_DIR),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        shell=(sys.platform == "win32"),
    )

    processes.append(("Frontend", proc))
    return proc


def wait_for_server(url, timeout=15):
    """
    Poll a URL until it responds or timeout is reached.
    Used to confirm the backend is up before opening the browser.
    """
    import urllib.request

    start = time.time()
    while time.time() - start < timeout:
        try:
            urllib.request.urlopen(url, timeout=2)
            return True
        except Exception:
            time.sleep(1)
    return False


def cleanup(signum=None, frame=None):
    """Gracefully terminate all child processes on exit."""
    print(f"\n\n  {Colors.YELLOW}Shutting down AegisOnboard...{Colors.RESET}")

    for name, proc in processes:
        if proc.poll() is None:
            print_info(f"Stopping {name} (PID {proc.pid})...")
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()

    print_success("All services stopped. Goodbye!")
    sys.exit(0)


# ──────────────────────────────────────────────────────────
# Main entry point
# ──────────────────────────────────────────────────────────
def main():
    """
    Orchestrates the entire startup sequence:
    1. Show banner
    2. Check prerequisites
    3. Install dependencies
    4. Launch backend + frontend
    5. Open browser
    """

    # Enable colored output on Windows
    enable_windows_ansi()

    # Register cleanup handler for Ctrl+C
    signal.signal(signal.SIGINT, cleanup)

    # ── Banner ──
    print_banner()

    # ── Prerequisite checks ──
    check_prerequisites()

    # ── Python dependencies ──
    install_python_dependencies()

    # ── Frontend dependencies ──
    install_frontend_dependencies()

    # ── Environment file ──
    setup_env_file()

    # ── System Diagnostics ──
    get_system_info()

    # ── Launch ──
    print_step(6, 6, "Launching AegisOnboard")

    backend_proc = launch_backend()

    # Give the backend a moment to initialize before starting frontend
    time.sleep(2)

    frontend_proc = launch_frontend()

    # Wait for backend health check to pass
    print_info("Waiting for backend to be ready...")
    backend_ready = wait_for_server(f"http://localhost:{BACKEND_PORT}/health")

    if backend_ready:
        print_success(f"Backend is live at http://localhost:{BACKEND_PORT}")
        print_success(f"API docs at http://localhost:{BACKEND_PORT}/docs")
    else:
        print_warning("Backend did not respond within timeout. It may still be loading.")

    # Give frontend a moment to compile
    time.sleep(3)
    print_success(f"Frontend is live at http://localhost:{FRONTEND_PORT}")

    # Open the browser
    print_info("Opening browser...")
    webbrowser.open(f"http://localhost:{FRONTEND_PORT}")

    # ── Running ──
    print(f"""
  {Colors.GREEN}{Colors.BOLD}
  ┌──────────────────────────────────────────────────────┐
  │          AegisOnboard is running!                    │
  │                                                      │
  │  Frontend:  http://localhost:{FRONTEND_PORT}                  │
  │  Backend:   http://localhost:{BACKEND_PORT}                  │
  │  API Docs:  http://localhost:{BACKEND_PORT}/docs              │
  │                                                      │
  │  Press Ctrl+C to stop all services.                  │
  └──────────────────────────────────────────────────────┘
  {Colors.RESET}""")

    def stream_output(proc, name, color, log_file_obj):
        """Read lines from a subprocess and write to terminal + log file."""
        for line_bytes in iter(proc.stdout.readline, b''):
            line = line_bytes.decode("utf-8", errors="replace").rstrip()
            if not line:
                continue
            
            # Log to file
            timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            log_file_obj.write(f"[{timestamp}] [{name}] {line}\n")
            log_file_obj.flush()
            
            # Print to terminal
            print(f"  {color}[{name}]{Colors.RESET} {line}")

    # Set up logging
    timestamp_str = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    log_file_path = PROJECT_ROOT / f"aegisonboard_run_{timestamp_str}.log"
    print_info(f"Logging all output to {log_file_path.name}")
    
    log_file = open(log_file_path, "a", encoding="utf-8")
    
    backend_thread = threading.Thread(
        target=stream_output, 
        args=(backend_proc, "backend", Colors.DIM, log_file), 
        daemon=True
    )
    backend_thread.start()
    
    frontend_thread = threading.Thread(
        target=stream_output, 
        args=(frontend_proc, "frontend", Colors.CYAN, log_file), 
        daemon=True
    )
    frontend_thread.start()

    # Stream backend output to terminal so the user can see logs
    try:
        while True:
            time.sleep(1)
            # If both processes have exited
            if backend_proc.poll() is not None and frontend_proc.poll() is not None:
                print_error("All processes exited unexpectedly.")
                cleanup()
                break
    except KeyboardInterrupt:
        cleanup()
    finally:
        log_file.close()


if __name__ == "__main__":
    main()
