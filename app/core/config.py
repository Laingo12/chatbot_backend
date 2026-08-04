"""
Configuration centralisée du backend.
Toutes les valeurs sensibles viennent des variables d'environnement (.env).
"""
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # --- App ---
    APP_NAME: str = "BotConnect API"
    ENV: str = "development"
    DEBUG: bool = True

    # --- Base de données ---
    DATABASE_URL: str = "sqlite+aiosqlite:///./botconnect.db"

    # --- Meta (WhatsApp Cloud API + Messenger) ---
    META_APP_SECRET: str = ""
    META_VERIFY_TOKEN: str = "changeme-verify-token"
    META_GRAPH_API_VERSION: str = "v21.0"
    META_GRAPH_BASE_URL: str = "https://graph.facebook.com"

    # --- Gemini (NLU + génération de réponses) ---
    GEMINI_API_KEY: str = "AQ.Ab8RN6K6E4NPJWn7J-0W2eaJDFhtQ_b8CxF4Z0Ds846WnrAA1g"
    GEMINI_MODEL: str = "gemini-2.5-pro"

    # --- Google Calendar (Palier 3) ---
    GOOGLE_CALENDAR_CREDENTIALS_JSON: str = "./credentials/google_calendar.json"

    # --- Notifications (Palier 3) ---
    SENDGRID_API_KEY: str = ""
    SMS_PROVIDER_API_KEY: str = ""

    # --- Seuils métier ---
    NLU_CONFIDENCE_HANDOFF_THRESHOLD: float = 0.55  # sous ce seuil -> handoff humain


@lru_cache
def get_settings() -> Settings:
    """Instance unique (cache) des settings, injectée via Depends()."""
    return Settings()
