import os
import logging
from pathlib import Path
from dotenv import load_dotenv

# Find .env in the current directory or parent directory
BASE_DIR = Path(__file__).resolve().parent.parent
env_path = BASE_DIR / ".env"
load_dotenv(dotenv_path=env_path)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
)
logger = logging.getLogger("blog_automation")

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
WIX_TOKEN = os.getenv("WIX_TOKEN", "").strip()
WIX_SITE_ID = os.getenv("WIX_SITE_ID", "").strip()
WIX_API_BASE = os.getenv("WIX_API_BASE", "https://www.wixapis.com").strip()

# Log warning if missing but don't crash startup immediately so healthcheck works
if not GROQ_API_KEY:
    logger.warning("GROQ_API_KEY is not configured in environment variables.")
if not WIX_TOKEN:
    logger.warning("WIX_TOKEN is not configured in environment variables.")
if not WIX_SITE_ID:
    logger.warning("WIX_SITE_ID is not configured in environment variables.")
