# 제출 전 검증 결과 — HEARING_NOTE (Core)

작성일: 2026-11-12

| 단계 | 명령 | 결과 | 비고 |
|------|------|------|------|
| Core install | `pip install fastapi uvicorn pydantic python-multipart python-dotenv pytest` (Poetry 대신 pip로 동등 검증) | PASS | Python 3.11.2 (요구사항 >=3.11,<3.12 충족). 이 환경에 Poetry가 없어 `poetry.lock`은 아직 없음 |
| Core test | `pytest -q` (`core/tests/test_convert.py`) | PASS | 2개 테스트 통과 — PDF가 아닌 파일 거부(400), 샘플 PDF 변환 시 표 1개·그림 2개(Flask 쪽과 동일 샘플·동일 개수) |
| Core 기동 | `uvicorn app.main:app --port 8000` (core/ 폴더에서 실행) | PASS | `/docs` 200 OK |
| **실제 변환(E2E)** | curl로 `samples/예시_정렬알고리즘.pdf`를 `/tools/hearing-note/convert` 에 업로드 | **PASS** | `n_tables=1, n_figures=2, n_formulas=0, n_pages=4` — 기존 Flask `/convert` 결과와 동일함을 확인 |
| 기존 Flask 전체 테스트 | `pytest -q` (저장소 맨 위, `tests/`) | PASS | 100개 전부 통과 (Core 추가로 인한 회귀 없음) |
| API_SPEC 확인 | 수기 검토 | PASS | 요청/응답 필드가 `ConvertResult` 스키마·`hearing_note.pipeline.run()` 출력과 1:1 일치 |

## 남은 일 (제출 전 직접 확인 필요)

1. **poetry.lock 생성**: 이 환경에는 Poetry가 없어 `pip install`로 대체 검증했다. `cd core && poetry lock` 한 번
   실행해 `poetry.lock`을 추가해야 한다.
2. **Frontend/Backend 축 포함 여부**: 현재 `axes: {frontend:false, backend:false}`. 포함 여부가 정해지면
   `tool-manifest.json`·`API_SPEC.md`·이 문서를 같이 갱신한다.
3. **CommonResponse 등 확인 필요 항목**: `API_SPEC.md` 4번 참고.

## 사람 판정 (O/X)

|  |  |
|---|---|
| 구조 검증 (README/tool-manifest/축별 소스) |  |
| 보안 검증 (.env 실값·키 없음) |  |
| 버전 검증 (요구 스택과 호환) |  |
| 빌드 검증 (재현 가능) |  |
| API 검증 |  |
