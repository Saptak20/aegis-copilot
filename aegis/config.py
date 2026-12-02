"""Configuration loading for AEGIS."""

from dataclasses import dataclass
import os

from dotenv import load_dotenv


class ConfigurationError(ValueError):
    """Raised when required application configuration is absent or invalid."""


@dataclass(frozen=True)
class Settings:
    """Settings required by AEGIS core services and agents."""

    # LLM Provider selection
    llm_provider: str = "anthropic"  # "anthropic" or "gemini"

    # Anthropic settings
    api_key: str = ""
    model: str = "claude-3-5-sonnet-latest"
    base_url: str = "https://api.anthropic.com"

    # Gemini settings
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"

    # GitHub settings
    github_token: str | None = None

    # Database settings
    database_path: str = "aegis.db"

    @classmethod
    def from_environment(cls) -> "Settings":
        """Load settings from environment variables and an optional local .env file."""
        load_dotenv()

        llm_provider = os.getenv("LLM_PROVIDER", "anthropic").lower()
        if llm_provider not in ("anthropic", "gemini"):
            raise ConfigurationError(
                f"Invalid LLM_PROVIDER: '{llm_provider}'. Must be 'anthropic' or 'gemini'."
            )

        # Anthropic settings
        api_key = (
            os.getenv("LLM_API_KEY")
            or os.getenv("ANTHROPIC_AUTH_TOKEN")
            or os.getenv("ANTHROPIC_API_KEY")
            or os.getenv("OPENAI_API_KEY")
            or ""
        )
        base_url = (
            os.getenv("LLM_BASE_URL")
            or os.getenv("ANTHROPIC_BASE_URL")
            or os.getenv("OPENAI_BASE_URL")
            or "https://api.anthropic.com"
        )
        model = os.getenv("LLM_MODEL") or os.getenv("OPENAI_MODEL") or "claude-3-5-sonnet-latest"

        # Gemini settings
        gemini_api_key = os.getenv("GEMINI_API_KEY", "")
        gemini_model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

        # Validate required keys based on selected provider
        if llm_provider == "anthropic" and not api_key:
            raise ConfigurationError(
                "API key is missing for Anthropic provider. Set LLM_API_KEY, ANTHROPIC_AUTH_TOKEN, or OPENAI_API_KEY in environment or .env."
            )
        if llm_provider == "gemini" and not gemini_api_key:
            raise ConfigurationError(
                "API key is missing for Gemini provider. Set GEMINI_API_KEY in environment or .env."
            )

        github_token = os.getenv("GITHUB_TOKEN") or None
        database_path = os.getenv("DATABASE_PATH", "aegis.db")

        return cls(
            llm_provider=llm_provider,
            api_key=api_key,
            model=model,
            base_url=base_url,
            gemini_api_key=gemini_api_key,
            gemini_model=gemini_model,
            github_token=github_token,
            database_path=database_path,
        )