"""Central configuration. Environment only holds bootstrap values;
everything else lives encrypted in the database."""
from functools import lru_cache
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    public_url: str = "http://localhost:8080"
    netscope_mode: str = "full"
    tz: str = "UTC"
    default_locale: str | None = None

    secret_key: str
    master_key: str

    postgres_host: str = "postgres"
    postgres_db: str = "netscope"
    postgres_user: str = "netscope"
    postgres_password: str
    redis_url: str = "redis://redis:6379/0"
    vm_url: str = "http://victoriametrics:8428"

    oidc_enabled: bool = False
    oidc_issuer: str | None = None
    oidc_client_id: str | None = None
    oidc_client_secret: str | None = None
    oidc_scopes: str = "openid profile email roles"

    tsdb_retention_high: str = "7d"
    tsdb_retention_low: str = "90d"

    @property
    def database_url(self) -> str:
        return (
            f"postgresql+asyncpg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}/{self.postgres_db}"
        )

    @property
    def cors_origins(self) -> list[str]:
        return [self.public_url, "http://localhost:5173"]

    class Config:
        env_file = ".env"
        case_sensitive = False


@lru_cache
def get_settings() -> Settings:
    return Settings()
