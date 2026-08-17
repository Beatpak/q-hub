from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # 로컬 실행(api/ 디렉터리)에서는 루트 .env를 기본으로 읽고,
    # 기존 api/.env 값이 있으면 해당 값으로 덮어쓴다. 배포 환경변수는 항상 최우선이다.
    model_config = SettingsConfigDict(env_file=("../.env", ".env"), extra="ignore")

    database_url: str = "postgresql+psycopg://qhub:qhub@localhost:5432/qhub"
    # 이전 로컬 설정과의 호환용. 운영 스크린샷은 Supabase Storage를 사용한다.
    artifacts_dir: str = "./artifacts"
    anthropic_api_key: str | None = None
    tc_skill_path: str = "./skills/qa-testcase-writer/SKILL.md"
    tc_generation_model: str = "claude-opus-4-8"
    figma_token: str | None = None

    local_run_timeout_sec: int = 1800

    jenkins_url: str | None = None
    jenkins_user: str | None = None
    jenkins_token: str | None = None

    cors_origins: list[str] = ["http://localhost:3000"]
    cors_origin_regex: str | None = None

    supabase_url: str | None = None
    supabase_secret_key: str | None = None
    allowed_emails: str = ""
    callback_token: str | None = None
    app_timezone: str = "Asia/Seoul"
    environment: str = "development"
    auth_required: bool = True
    artifact_bucket: str = "run-artifacts"
    artifact_signed_url_ttl: int = 300

    @property
    def allowed_email_set(self) -> set[str]:
        return {email.strip().lower() for email in self.allowed_emails.split(",") if email.strip()}

    def is_email_allowed(self, email: str) -> bool:
        rules = self.allowed_email_set
        # "*" 단독 규칙이면 인증(JWT 검증)만 통과하면 모든 Google 계정을 허용한다.
        if "*" in rules:
            return True
        normalized = email.strip().lower()
        for rule in rules:
            if rule.startswith("*@"):
                if normalized.endswith(rule[1:]):
                    return True
            elif normalized == rule:
                return True
        return False


settings = Settings()
