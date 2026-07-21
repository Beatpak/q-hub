# Q-hub 배포 가이드

Q-hub 운영 구성은 Vercel의 Next.js Web, 장기 실행 Docker 기반 FastAPI, Supabase Auth/PostgreSQL/Storage로 나뉜다. FastAPI는 APScheduler 중복 실행을 막기 위해 초기 운영에서 반드시 1개 인스턴스로 실행한다.

## 1. Supabase

1. 새 프로젝트를 만들고 Google Auth provider와 비대칭 JWT signing key를 활성화한다.
2. URL Configuration에 `http://localhost:3000/auth/callback`과 운영 Web의 `https://<web-domain>/auth/callback`을 등록한다.
3. 비공개 `run-artifacts` Storage bucket을 만든다. 브라우저용 Storage RLS policy는 추가하지 않는다.
4. FastAPI 배포 전에 `cd api && alembic upgrade head`를 실행한다. 마이그레이션은 앱 테이블의 RLS를 활성화하며, 데이터 접근은 DB 연결을 가진 FastAPI만 수행한다.
5. 운영 데이터는 빈 DB에서 시작한다. 로컬 PostgreSQL 데이터는 별도로 복사하지 않는다.

장기 실행 호스트가 IPv6를 지원하면 Supabase direct connection을, IPv4 전용이면 Supavisor session mode 연결 문자열을 `DATABASE_URL`로 사용한다. SQLAlchemy용 URL은 `postgresql+psycopg://` 형식이어야 한다.

## 2. FastAPI Docker

`api/Dockerfile`을 빌드해 배포한다. 컨테이너는 migration 적용 후 Uvicorn 1 worker를 실행하고 `/health`를 제공한다.

필수 환경변수:

- `ENVIRONMENT=production`, `AUTH_REQUIRED=true`, `APP_TIMEZONE=Asia/Seoul`
- `DATABASE_URL`, `SUPABASE_URL`, `SUPABASE_SECRET_KEY`
- `ALLOWED_EMAILS`: 쉼표로 구분한 이메일 또는 도메인 와일드카드 목록(예: `qa@example.com,*@aswemake.com`)
- `CALLBACK_TOKEN`: Jenkins와 공유하는 충분히 긴 무작위 비밀값
- `CORS_ORIGINS`: JSON 배열 형식의 운영 Web origin
- `ANTHROPIC_API_KEY` 및 필요한 경우 `FIGMA_TOKEN`, `JENKINS_URL`, `JENKINS_USER`, `JENKINS_TOKEN`

요구되는 네트워크는 Supabase, Anthropic, Figma, Jenkins 대상 outbound와 Jenkins가 접근할 수 있는 HTTPS inbound다. 다중 인스턴스 전환 전에는 APScheduler와 poller를 별도 worker로 분리해야 한다.

## 3. Vercel Web

같은 Git 저장소를 연결하고 Root Directory를 `web`으로 지정한다. 다음 값을 Build/Runtime 환경에 모두 등록한다.

- `NEXT_PUBLIC_API_URL=https://<api-domain>`
- `NEXT_PUBLIC_SUPABASE_URL=https://<project>.supabase.co`
- `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY=sb_publishable_...`

FastAPI의 `CORS_ORIGINS`에는 확정된 Vercel 운영 도메인만 기본 허용한다. Preview 로그인이 필요하면 프로젝트 범위로 제한된 `CORS_ORIGIN_REGEX`와 Supabase Preview redirect URL을 별도로 추가한다.

## 4. Jenkins

Jenkins Credentials에 `qhub-api-url`과 secret text 타입 `qhub-callback-token`을 등록한다. 후자의 값은 API `CALLBACK_TOKEN`과 같아야 한다. 콜백은 `X-QHub-Callback-Token` 헤더로 인증된다.

## 5. 배포 확인

1. `/health`가 로그인 없이 200을 반환하는지 확인한다.
2. 허용/비허용 Google 계정의 로그인 결과를 각각 확인한다.
3. 사용자 A가 올린 CSV를 허용 사용자 B가 조회·수정할 수 있는지 확인한다.
4. TC 생성 완료 후 API 재시작에도 결과와 작업 상태가 남는지 확인한다.
5. Jenkins 콜백과 private Storage signed screenshot URL을 확인한다.
