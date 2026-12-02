"""Module 01: Shared Application Configuration."""
import os
from dotenv import load_dotenv

load_dotenv(override=True)

APP_TITLE: str = "Project Pilot — Goal & Sub-Task Command Center"
APP_VERSION: str = "2.0.0"
DEFAULT_DB_PATH: str = os.getenv("PILOT_DB_PATH", "project_pilot.db")
BACKUP_JSON_PATH: str = "tasks_backup.json"
GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
DEFAULT_OLLAMA_MODEL: str = "llama3.2:latest"
DEFAULT_GROQ_MODEL: str = "openai/gpt-oss-20b"
