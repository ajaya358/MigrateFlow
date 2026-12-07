import os
import re
from pathlib import Path
from urllib.parse import urlsplit

from pydantic import BaseModel, Field, SecretStr, model_validator

DATA_DIR = Path(__file__).resolve().parents[2] / "data"
SAMPLE = DATA_DIR / "input" / "patients.csv"


class Settings(BaseModel):
    shc_api_url: str = "https://api.mock-shc.com/v1/patients"
    shc_api_token: SecretStr = SecretStr("")
    csv_path: Path = SAMPLE
    output_dir: Path = DATA_DIR / "output"
    batch_size: int = Field(100, ge=1, le=100)
    rate_limit_per_second: int = Field(5, ge=1, le=5)
    max_retries: int = Field(2, ge=0, le=5)
    retry_base_delay: float = Field(0.25, gt=0, le=30)
    retry_max_delay: float = Field(5, gt=0, le=60)
    request_timeout: float = Field(5, gt=0, le=30)
    app_env: str = "local"
    demo_mode: bool = True
    allow_custom_uploads: bool = False
    allowed_origins: str = "http://localhost:3000"
    reviewer_auth_enabled: bool = False
    reviewer_password_hash: SecretStr = SecretStr("")
    max_upload_size: int = Field(2_000_000, ge=1, le=20_000_000)
    max_records: int = Field(10_000, ge=1, le=100_000)

    @model_validator(mode="after")
    def check_consistency(self):
        url = urlsplit(self.shc_api_url)
        if url.scheme not in {"http", "https"} or not url.hostname or url.username is not None:
            raise ValueError("SHC_API_URL must be an HTTP(S) endpoint without credentials")
        token = self.shc_api_token.get_secret_value()
        if token and not re.fullmatch(r"[A-Za-z0-9._~+/\-]+=*", token):
            raise ValueError("SHC_API_TOKEN must use the Bearer token character set")
        if self.retry_base_delay > self.retry_max_delay:
            raise ValueError("retry delay bounds are inconsistent")
        if self.app_env == "production" and not self.demo_mode:
            raise ValueError("the production web profile requires demo mode")
        if "*" in self.allowed_origins:
            raise ValueError("configure explicit CORS origins")
        return self

    @classmethod
    def from_env(cls, **overrides):
        values = {name: os.environ[name.upper()] for name in cls.model_fields
                  if name.upper() in os.environ}
        return cls.model_validate(values | overrides)
