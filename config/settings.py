"""
Configurações globais do sistema AI Automation LinkedIn.
"""
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# ── Base Paths ─────────────────────────────────────────────
BASE_DIR = Path(__file__).parent.parent
CURRICULOS_DIR = BASE_DIR / os.getenv("CURRICULOS_DIR", "curriculos")
LOGS_DIR = BASE_DIR / os.getenv("LOGS_DIR", "logs")
BASE_RESUME_PATH = BASE_DIR / os.getenv("BASE_RESUME_PATH", "curriculos/curriculo_base.pdf")

# Garante diretórios existam
CURRICULOS_DIR.mkdir(parents=True, exist_ok=True)
LOGS_DIR.mkdir(parents=True, exist_ok=True)

# ── LinkedIn Credentials ────────────────────────────────────
LINKEDIN_EMAIL = os.getenv("LINKEDIN_EMAIL", "")
LINKEDIN_PASSWORD = os.getenv("LINKEDIN_PASSWORD", "")

# ── OpenAI ─────────────────────────────────────────────────
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")

# ── ATS ────────────────────────────────────────────────────
ATS_THRESHOLD = int(os.getenv("ATS_THRESHOLD", "60"))
MAX_RETRIES = int(os.getenv("MAX_RETRIES", "3"))
DEFAULT_SALARY = os.getenv("DEFAULT_SALARY", "")

# ── Browser ────────────────────────────────────────────────
HEADLESS = os.getenv("HEADLESS", "false").lower() == "true"
BROWSER_TIMEOUT = int(os.getenv("BROWSER_TIMEOUT", "30000"))

# ── LinkedIn URLs ───────────────────────────────────────────
LINKEDIN_LOGIN_URL = "https://www.linkedin.com/login"
LINKEDIN_JOBS_URL = "https://www.linkedin.com/jobs/search/"

# ── Log File ───────────────────────────────────────────────
LOG_FILE = LOGS_DIR / "applications.log"
