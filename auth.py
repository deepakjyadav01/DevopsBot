import os
import base64
from dotenv import load_dotenv

# Load env vars
load_dotenv()

# Read from .env
ORG = os.getenv("AZURE_ORG_URL")
PROJECT = os.getenv("AZURE_PROJECT")
TEAM = os.getenv("AZURE_TEAM")
PAT = os.getenv("AZURE_PAT")


API = "7.1-preview.1"

# --- Auth Helper ---
def auth_headers(pat: str = PAT):
    """Generate authorization headers using PAT"""
    token = base64.b64encode(f":{pat}".encode()).decode()
    return {"Authorization": f"Basic {token}"}

# Global headers
H = auth_headers(PAT)
