from pydantic_settings import BaseSettings
from typing import List


class Settings(BaseSettings):
    # Backend services — server-side only
    lm_studio_url: str = "http://localhost:1234"
    lm_studio_token: str = ""

    swarmui_url: str = "http://localhost:7801"
    swarmui_token: str = ""

    # IEQ
    ieq_secret_key: str = "change-me"
    database_url: str = "sqlite+aiosqlite:////data/ieq.db"
    redis_url: str = "redis://localhost:6379/0"
    public_host: str = "http://localhost:3000"

    # CORS
    allowed_origins: List[str] = ["http://localhost:3000", "http://localhost"]

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"

    @property
    def allowed_origins_list(self) -> List[str]:
        if isinstance(self.allowed_origins, str):
            return [o.strip() for o in self.allowed_origins.split(",")]
        return self.allowed_origins


settings = Settings()
