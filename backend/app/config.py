from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

from pydantic import AnyHttpUrl, Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="FOGGUARD_",
        env_file=Path(__file__).resolve().parents[1] / ".env",
        extra="ignore",
    )

    open_meteo_url: AnyHttpUrl = AnyHttpUrl("https://api.open-meteo.com/v1/forecast")
    osrm_url: AnyHttpUrl = AnyHttpUrl("https://router.project-osrm.org/route/v1/driving")
    nws_alerts_url: AnyHttpUrl = AnyHttpUrl("https://api.weather.gov/alerts/active")
    nws_user_agent: str = "FogGuard/0.3 route-risk preview"
    weather_cache_seconds: int = Field(default=600, ge=0, le=3600)
    model_path: Path = Path(__file__).resolve().parents[2] / "ml" / "artifacts" / "fog_model.joblib"

    aws_region: str | None = None
    bedrock_model_id: str | None = None
    cognito_issuer: AnyHttpUrl | None = None
    cognito_client_id: str | None = None
    monitor_table: str | None = None
    sns_topic_prefix: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_-]{1,120}$")
    model_bucket: str | None = None
    model_key: str | None = None
    model_sha256: str | None = Field(default=None, pattern=r"^[a-fA-F0-9]{64}$")
    model_version_id: str | None = None

    @model_validator(mode="after")
    def validate_model_location(self):
        if self.cognito_issuer and self.cognito_issuer.scheme != "https":
            raise ValueError("The Cognito issuer must use HTTPS.")
        if self.model_bucket and not (self.model_key and self.model_sha256):
            raise ValueError("An S3 model requires a bucket, object key, and pinned SHA-256.")
        return self

    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
    ]


    @field_validator("cors_origins")
    @classmethod
    def validate_cors_origins(cls, origins: list[str]) -> list[str]:
        normalized = []
        for raw in origins:
            origin = raw.strip()
            url = urlsplit(origin)
            if (
                url.scheme not in {"http", "https"}
                or not url.hostname or "*" in origin or url.username is not None
                or url.path not in {"", "/"} or url.query or url.fragment
                or (url.scheme == "http" and url.hostname not in {"localhost", "127.0.0.1", "::1"})
            ):
                raise ValueError("CORS origins must be exact HTTPS origins or HTTP loopback origins.")
            # Parse the port to reject malformed or out-of-range values.
            _ = url.port
            normalized.append(f"{url.scheme}://{url.netloc.lower()}")
        return list(dict.fromkeys(normalized))


@lru_cache
def get_settings() -> Settings:
    return Settings()
