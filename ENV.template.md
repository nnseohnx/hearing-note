# 환경 변수 (ENV.template)

실값은 적지 않는다. 변수명·용도·예시 형식만 적는다. (`.env.example` 과 같은 내용을 표로 정리한 것)

## Core (`core/.env` 또는 저장소 맨 위 `.env`)

| 변수명 | 설명 | 예시 형식 |
|--------|------|-----------|
| `ANTHROPIC_API_KEY` | Claude 비전 모델 사용 시 (Gemini와 둘 중 하나만 있으면 됨) | `sk-ant-...` |
| `CLAUDE_MODEL` | Claude 모델명 (기본값 `claude-sonnet-5`) | `claude-sonnet-5` |
| `GEMINI_API_KEY` | Gemini 비전 모델 사용 시 | `AIza...` |
| `GEMINI_MODEL` | Gemini 모델명 (기본값 `gemini-2.5-flash`) | `gemini-2.5-flash` |

키가 하나도 없어도 Core는 동작한다 (그림 속 글자만으로 기본 안내를 만든다).

## Backend / Frontend

현재 `axes.backend`·`axes.frontend` 는 `false` 이므로 해당 사항 없음 (추가되면 이 문서도 같이 갱신한다).
