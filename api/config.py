from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env")

    database_url: str = "postgresql+psycopg://qhub:qhub@localhost:5432/qhub"
    artifacts_dir: str = "./artifacts"
    anthropic_api_key: str | None = None
    tc_skill_path: str = "./skills/qa-testcase-writer/SKILL.md"
    tc_generation_model: str = "claude-opus-4-8"
    figma_token: str | None = None

    jenkins_url: str | None = None
    jenkins_user: str | None = None
    jenkins_token: str | None = None

    cors_origins: list[str] = ["http://localhost:3000"]


settings = Settings()
