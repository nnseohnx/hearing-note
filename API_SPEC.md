# 도구 API 명세 — HEARING_NOTE

## 1. 개요

- **도구 이름**: 들리는 강의노트
- **toolCode**: `HEARING_NOTE`
- **희망 Base URL**: `/api/tools/hearing-note` (현재는 Backend 축이 없어 Core가 직접 `/tools/hearing-note`로 응답한다. 최종 주소는 플랫폼 쪽에서 정한다.)

## 2. 인증

- Core 단독 실행 시에는 별도 인증이 없다.
- Backend 축이 추가되면 `Authorization: Bearer {accessToken}` (JWT) 을 전제로 한다. (지금은 해당 없음)

## 3. 엔드포인트

| 메서드 | 경로 | 설명 |
|--------|------|------|
| POST | `/tools/hearing-note/convert` | 강의자료 PDF 1개 → 표·그림·수식 설명이 담긴 결과 |

### 요청 (multipart/form-data)

Content-Type 은 직접 지정하지 않는다 (브라우저/Axios가 boundary를 자동 생성하도록 둔다).

| 필드 | 타입 | 필수 | 설명 |
|------|------|------|------|
| `pdf` | file | ✅ | 강의자료 PDF |
| `lecture` | text | | 강의 제목 (기본값 "강의자료") |

### 응답 (`ConvertResult`)

```json
{
  "lecture": "정렬",
  "pages": [
    {
      "number": 1,
      "title": "정렬 알고리즘",
      "tables": [
        {"no": 1, "rows": [["이름","값"]], "row_header": true, "title": "...", "summary": "...", "sentences": ["..."]}
      ],
      "figures": [
        {"no": 1, "caption": "...", "inner_text": ["..."], "img": "data:image/png;base64,...",
         "decorative": false, "kind": "막대그래프", "summary": "...", "detail": "...",
         "data": [["항목","값"]], "evidence": ["..."], "warn": [], "note": null}
      ],
      "formulas": [
        {"no": 1, "source": "...", "latex": "...", "reading": "...", "mathml": "...", "unknown": [], "ok": true}
      ]
    }
  ],
  "n_tables": 1, "n_figures": 2, "n_formulas": 0, "n_pages": 4
}
```

### 예외 응답

| 상황 | 상태 코드 | 비고 |
|------|-----------|------|
| PDF가 아닌 파일 | 400 | `detail`에 사유 |
| PDF를 읽지 못함(손상 등) | 422 | `detail`에 오류 종류 |

- 그림 설명에 AI 키가 없으면 500 에러 대신, 그림 속 글자만으로 만든 기본 안내가 `figures[].note`에 담겨 정상(200) 응답한다.
- 설명 속 숫자가 원본 글에 없으면 `figures[].warn`에 담겨 "확인 필요"임을 알 수 있다.

## 4. 확인 필요 (추측하지 않고 열어 둔 것)

- Backend 축을 추가할 때 플랫폼 공통 응답 포맷(`CommonResponse`)의 정확한 필드는 이 저장소만으로는 알 수 없다.
  **추측해서 쓰지 않고, 정해지면 이 문서를 갱신한다.**
- 최종 메뉴·주소, 인증 토큰 검증 주체도 같은 이유로 확인 필요 상태다.
- Core가 쓰는 라이브러리 중 대표 의존성 표에 없는 것(PDF 파싱용 PyMuPDF)을 그대로 써도 되는지 확인 필요.
- 외부 AI API(Anthropic, Gemini) 호출을 Core에서 직접 해도 되는지, 아니면 별도 경유가 필요한지 확인 필요.

## 5. 참고 — 기존 Flask 서비스와의 관계

이 API는 저장소에 이미 있는 Flask 서비스(`app.py`, `/convert`)와 **같은 로직**(`hearing_note/` 패키지)을
그대로 불러와 쓴다. 화면 입출력 방식만 다르고 변환 결과는 같다. Flask 서비스는 그대로 유지된다.
