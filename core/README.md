# Core — 들리는 강의노트

## 1. 도구 개요

- **목적**: 강의자료 PDF를 올리면 표·그림·수식을 찾아 스크린리더용 설명으로 바꿔 돌려준다.
- **주요 사용자**: 이 Core를 호출하는 서버(Backend) 또는 로컬 개발자.
- **제공 기능**: PDF 1개 → 표 구조화 요약, 맥락 기반 그림 설명(한 줄 요약 → 상세), 수식 한국어 읽기 + MathML,
  원본에 없는 숫자 "확인 필요" 표시. (자세한 설명은 저장소 맨 위 [README.md](../README.md), 내부 로직은
  [`../hearing_note/`](../hearing_note/) 참고)

## 2. 축 구성

- [ ] Frontend
- [ ] Backend
- [x] Core

지금은 Core만 제출 대상이다. Frontend/Backend 추가 여부는 아직 정해지지 않았다.

## 3. 빌드·실행

### Core

- Python 3.11.x, Poetry
- 설치: `poetry install --extras dev` (이 환경에는 Poetry가 없어 `pip install -e .[dev]` 로 대체 검증함. 자세한 내용은 `../TEST_RESULT.md`)
- 실행: `poetry run uvicorn app.main:app --reload --port 8000` (저장소 맨 위에서가 아니라 **이 `core/` 폴더에서** 실행)
- 테스트: `poetry run pytest -q`
- Swagger: `http://localhost:8000/docs`

이 Core는 새 로직을 만들지 않고 저장소 맨 위의 `hearing_note/` 패키지를 그대로 불러와 쓴다
(`app/main.py`가 저장소 맨 위를 `sys.path`에 추가). 그래서 Flask 쪽(`app.py`)과 Core 쪽이
항상 같은 결과를 낸다 — 로직을 두 번 고칠 필요가 없다.

## 4. 환경 변수

| 변수명 | 설명 | 예시 형식 |
|--------|------|-----------|
| `ANTHROPIC_API_KEY` | Claude 비전 모델 (Gemini와 둘 중 하나) | `sk-ant-...` |
| `CLAUDE_MODEL` | 기본값 `claude-sonnet-5` | `claude-sonnet-5` |
| `GEMINI_API_KEY` | Gemini 비전 모델 | `AIza...` |
| `GEMINI_MODEL` | 기본값 `gemini-2.5-flash` | `gemini-2.5-flash` |

저장소 맨 위의 `.env`를 그대로 읽는다 (`core/.env`를 따로 둬도 된다). 키가 없어도 500 에러 없이
그림 속 글자만으로 기본 안내를 돌려준다.

## 5. 외부 의존성

- **DB**: 없음
- **Core/API**: Claude(Anthropic) 또는 Gemini(Google) 비전 API — 둘 다 선택 사항
- **기타**: PyMuPDF(PDF 파싱, hearing_note/pdf_extract.py 가 사용)

## 엔드포인트

| 메서드 | 경로 | 설명 |
|--------|------|------|
| POST | `/tools/hearing-note/convert` | PDF 1개 → 표·그림·수식 설명 (multipart/form-data: `pdf`, `lecture`) |

자세한 요청/응답 모양은 [`../API_SPEC.md`](../API_SPEC.md) 참고.

## 로컬 검증

```powershell
cd core
poetry install --extras dev
poetry run pytest -q
```

`core/tests/test_convert.py`는 저장소의 Flask 테스트(`tests/test_basic.py`)와 같은 샘플 PDF로,
같은 로직을 Core API로 호출해도 같은 개수(표 1개·그림 2개)가 나오는지 확인한다.
