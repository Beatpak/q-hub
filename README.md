# Q-hub

QA 테스트 관리 도구. 테스트케이스 관리 → 자동화 코드 생성 → 실행(Jenkins) → 결과·커버리지 가시화.

프로젝트 소개는 [PROJECT_OVERVIEW.md](./PROJECT_OVERVIEW.md) 참고.

## 로컬 실행

```bash
cp .env.example .env   # 값 채우기 (Jenkins 등)
docker compose up --build
```

- Web: http://localhost:3000
- API: http://localhost:8000 (문서: http://localhost:8000/docs)

API와 Web은 로컬 개발 시 저장소 루트의 `.env`를 공통으로 사용한다. Google 로그인 전에는
`SUPABASE_URL`, `SUPABASE_SECRET_KEY`, `NEXT_PUBLIC_SUPABASE_URL`,
`NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY`, `ALLOWED_EMAILS`, `CALLBACK_TOKEN`을 실제 값으로 설정한다.

## Docker 없이 실행

```bash
# API
cd api
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn main:app --reload

# Web (새 터미널)
cd web
npm install
npm run dev
```

## 구조

```
web/        Next.js (대시보드, 좌측 트리 메뉴)
api/        FastAPI (라우터/서비스/모델), Alembic 마이그레이션
jenkins/    Jenkinsfile 템플릿 (실행 인프라)
docker-compose.yml
```

Google 로그인, Supabase 및 운영 배포 설정은 [DEPLOYMENT.md](./DEPLOYMENT.md)를 참고한다.

## 구현 단계 (Phase)

| Phase | 내용 | 상태 |
|---|---|---|
| 0 | 스캐폴드 & DB 스키마 | ✅ |
| 1 | 테스트케이스 CSV 업로드/관리 | ⬜ |
| 2 | CSV → 자동화 코드 생성 | ⬜ |
| 3 | 실행: 환경변수·범위 선택 → Jenkins 트리거 | ⬜ |
| 4 | 실행 결과 로깅 + 실패 로그·스크린샷 | ⬜ |
| 5 | 스케줄 + 성공/실패 추이 리포트 | ⬜ |
| 6 | 커버리지 시각화 (전일/전주/전월/전년) | ⬜ |
| 7 | 대시보드 통합 | ⬜ |

계획 상세: `/Users/smpark/.claude/plans/piped-splashing-stroustrup.md`
