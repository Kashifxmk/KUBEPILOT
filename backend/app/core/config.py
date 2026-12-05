from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "postgresql+psycopg://kubepilot:kubepilot-local@localhost:5432/kubepilot"
    redis_url: str = "redis://localhost:6379/0"
    api_cors_origins: list[str] = ["http://localhost:5173"]
    cluster_source: Literal["mock", "kubernetes"] = Field(
        default="mock",
        validation_alias="KUBEPILOT_CLUSTER_SOURCE",
    )
    kubernetes_config_file: str | None = Field(default=None, validation_alias="KUBECONFIG")
    kubernetes_context: str | None = Field(default=None, validation_alias="KUBERNETES_CONTEXT")
    kubernetes_cluster_name: str | None = Field(default=None, validation_alias="KUBEPILOT_CLUSTER_NAME")
    prometheus_url: str | None = Field(default=None, validation_alias="PROMETHEUS_URL")
    prometheus_bearer_token: str | None = Field(
        default=None,
        validation_alias="PROMETHEUS_BEARER_TOKEN",
    )
    prometheus_timeout_seconds: float = Field(
        default=5.0,
        gt=0,
        le=30,
        validation_alias="PROMETHEUS_TIMEOUT_SECONDS",
    )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="ignore",
    )


settings = Settings()
