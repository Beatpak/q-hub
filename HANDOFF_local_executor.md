# 인수인계: 로컬 실행자 + 스케쥴 활성화 (진행 중)

> 다른 로컬 기기에서 이어서 작업하기 위한 문서. 브랜치: `feature/local-executor`

## 목표

Jenkins 없이 스케쥴/수동 실행이 실제로 동작하게 만든다. 기존엔 `JENKINS_URL`이 비어
있어 모든 실행이 조용히 `error`가 됐음.

## 완료된 작업 (이 브랜치, 커밋됨)

**API 컨테이너 안에서 playwright-pytest를 직접 실행하는 "로컬 실행자"를 추가.**

| 파일 | 내용 |
|---|---|
| `api/alembic/versions/0005_local_executor.py` | `run_configs.executor`(기본 local), `jenkins_job_name` nullable화, `runs.error_message` 추가 |
| `api/models/run.py` | 위 컬럼 반영 |
| `api/schemas/run.py` | executor 필드, jenkins 선택 시 job명 필수 validator, RunOut에 executor·error_message |
| `api/services/local_executor.py` | **핵심**. ThreadPoolExecutor(1) → ready 스크립트를 임시 dir에 소재화 → pytest subprocess → JUnit 파싱 → 스크린샷 업로드 → 결과 저장. 재시작 시 고아 run 정리 |
| `api/services/junit_parser.py` | JUnit XML → 콜백 summary 형태 dict (`jenkins/build_result_summary.py` 각색) |
| `api/services/result_ingest.py` | 결과 저장 로직을 콜백/로컬이 공유하도록 추출 |
| `api/services/run_trigger.py` | executor 분기. 에러 사유를 `error_message`에 기록 |
| `api/routers/runs.py` | 콜백이 `ingest_summary()` 호출하도록 리팩토링 |
| `api/config.py` | `local_run_timeout_sec=1800` |
| `api/main.py` | startup에서 `sweep_orphaned_runs()` |
| `api/requirements.txt` | pytest 8.3.3, pytest-playwright 0.8.0, playwright 1.61.0 |
| `api/Dockerfile` | `playwright install --with-deps chromium` (이미지 ~1GB 증가) |
| `web/app/run/page.tsx` | 실행자 select(기본 로컬), jenkins일 때만 job명 입력, 실행목록에 error_message |

### 검증 완료 (실제 실행)
- 통과 경로: queued→running→**passed**, run_results 저장 ✅
- 실패 경로: **failed** + 실패 스크린샷 Supabase Storage 업로드 ✅
- 마이그레이션 0005 적용, `/health` 200 ✅
- **주의**: Supabase에 `run-artifacts` 버킷이 없어서 이 세션에서 새로 생성함(private). 다른
  Supabase 프로젝트를 쓰면 버킷을 다시 만들어야 함.

### 매핑 규칙 (기존 그대로)
pytest 테스트 함수 이름 `test_tc_001` 의 `tc_001` → TC 번호(no) 1번에 결과 연결.
JUnit 파서가 `tc_(\d+)` 정규식으로 추출.

## 남은 작업: Git 연동 (설계만, 미구현)

**목표**: 이미 GitHub(private)에 있는 pytest 테스트 프로젝트를 통째로 clone해서 실행.
붙여넣기 방식은 공용 파일(conftest, 헬퍼)이 있는 프로젝트를 못 넣기 때문.

### 확정된 조건 (사용자 확인함)
- private 저장소
- pytest(playwright-pytest) 기반
- 결과를 TC별로 연결해야 함. 사용자 曰 "레포에 커버리지 자동 분석용으로 해둔 것"이
  있어 매핑에 참고 가능 → **레포의 테스트↔TC 매핑 규칙 실물 확인 필요** (미완)

### 설계 (예정)
```
RunConfig에 [repo URL + 브랜치] 추가 (+ private용 토큰은 .env/설정으로, 값은 사용자가 입력)
→ 로컬 실행자가 executor=="git"일 때 clone
→ 레포 루트에서 pytest 실행 (conftest/헬퍼 그대로)
→ JUnit 결과에서 테스트↔TC 매핑 → 기존 파이프라인 재사용
```

### 다음 세션에서 먼저 할 일
1. **레포의 매핑 규칙 확인**: 테스트가 TC를 어떻게 표시하는지 샘플 확인
   - `test_tc_001` 네이밍이면 → **수정 0**, 바로 동작
   - `@pytest.mark.tc(1)` 같은 마커면 → junit_parser에 마커 읽기 소폭 추가
   - TC 표시가 전혀 없으면 → 별도 매핑표 필요(범위 큼)
2. private 접근 방식 결정: GitHub PAT vs deploy key (토큰 값은 코드/커밋에 절대 넣지 말 것)
3. `RunConfig.executor`에 `"git"` 옵션 + repo/branch 컬럼 추가 (마이그레이션 0006)
4. `local_executor`에 clone 분기 추가

## 새 기기 셋업

```bash
git clone https://github.com/SooMinPark-aswemake/Q-hub.git
cd Q-hub
git checkout feature/local-executor
```

1. `.env` 준비 — **이 파일은 gitignore라 레포에 없음**. `.env.example`을 복사한 뒤 기존
   기기의 `.env` 값(Supabase URL/키, DATABASE_URL, ANTHROPIC_API_KEY, FIGMA_TOKEN,
   CALLBACK_TOKEN 등)을 안전한 경로로 옮겨와 채운다. 커밋 금지.
2. Docker(Colima) 기동: `colima start` (macOS)
3. 빌드·기동: `docker compose build api && docker compose up -d`
   - chromium 포함이라 첫 빌드가 몇 분 걸림
4. 마이그레이션 확인: `docker compose exec api alembic current` → `0005 (head)`
5. Supabase에 `run-artifacts` 버킷(private) 있는지 확인, 없으면 생성

## 참고 파일
- 전체 설계 원본: (이 세션의 plan) 로컬 실행자 계획
- Jenkins 경로는 그대로 보존됨: `jenkins/`, `api/services/jenkins_client.py`, `run_poller.py`
