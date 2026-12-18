import os
from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(BASE_DIR, ".env"))


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "ai-travel-planner-dev-secret-change-in-prod")
    DATABASE_DIR = os.getenv("DATABASE_DIR", BASE_DIR)
    USERS_DB_PATH = os.path.join(DATABASE_DIR, "users.db")
    TRIPS_DB_PATH = os.path.join(DATABASE_DIR, "travel_planner.db")

    # LLM configuration
    # Supported providers: "auto", "ollama", "openai", "groq", "gemini", "custom"
    LLM_PROVIDER = os.getenv("LLM_PROVIDER", "auto").strip().lower()
    OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434").rstrip("/")
    OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2")

    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
    OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

    GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
    GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

    LLM_BASE_URL = os.getenv("LLM_BASE_URL", "").strip()
    LLM_API_KEY = os.getenv("LLM_API_KEY", "").strip()
    LLM_MODEL = os.getenv("LLM_MODEL", "").strip()

    FRONTEND_DIST_DIR = os.path.join(BASE_DIR, "frontend", "dist")
