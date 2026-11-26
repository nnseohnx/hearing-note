# 들리는 강의노트 API 명세

## 1. 개요

- 도구 이름: 들리는 강의노트
- toolCode: `HEARING_NOTE`
- 희망 Base URL: `/api/tools/hearing-note` (최종 주소는 검토 후 확정)
- 흐름: 브라우저(Frontend) → Backend(`/api/...`) → Core. **Frontend는 Core를 직접 부르지 않습니다.**
- 필드 이름은 Core(파이썬)가 만든 그대로 `snake_case`입니다. Backend는 Core의 JSON을 바꾸지 않고 `data`에 담아 전달합니다.

## 2. 인증

- JWT Bearer 인증 사용: `Authorization: Bearer <access_token>`
- 대상: `/api/tools/hearing-note/**` 전체
- 내 컴퓨터에서 개발할 때는 환경변수 `HEARING_NOTE_REQUIRE_AUTH=false`(기본값)로 인증 검사를 끕니다.
- **확인 필요:** 토큰의 서명 검증은 서비스 공통 보안 설정이 맡는다고 가정했습니다.
  이 도구의 Backend는 `HEARING_NOTE_REQUIRE_AUTH=true`일 때 Bearer 토큰이 있는지만 검사합니다.
- Backend → Core 호출에는 인증을 붙이지 않습니다(내부망 호출 가정, **확인 필요**).

## 3. 엔드포인트 목록

경로는 모두 Base URL(`/api/tools/hearing-note`) 뒤에 붙습니다.

| 메서드 | 경로 | 설명 | 요청 스키마 | 응답 스키마 |
|--------|------|------|-------------|-------------|
| GET | `/provider` | 지금 그림 설명에 쓰는 방식(AI 종류) | 없음 | `CommonResponse<Provider>` |
| POST | `/convert` | PDF를 올려 표·그림·수식 설명 만들기 | `multipart/form-data`: `pdf`(파일, 필수), `lecture`(글자, 선택. 비우면 파일 이름에서 `.pdf`를 뺀 것, 밑줄은 띄어쓰기) | `CommonResponse<ConvertResponse>` |
| GET | `/results/{job}/html` | 변환 결과를 HTML 파일 하나로 내려받기 | 경로 변수 `job`(16진수 `0-9`, `a-f` 10자) | `text/html` 파일 (CommonResponse 아님) |
| GET | `/dataset` | 차트 데이터(시범) 목록 | 없음 | `CommonResponse<DatasetList>` |
| GET | `/dataset/{id}` | 차트 하나의 정답 설명과 값 표 | 경로 변수 `id`(숫자) | `CommonResponse<DatasetDetail>` |
| GET | `/dataset/{id}/image` | 차트 원본 이미지 | 경로 변수 `id` | `image/jpeg` 등 이미지 (CommonResponse 아님) |
| POST | `/dataset/{id}/describe` | AI가 차트를 보고 설명을 만들고 정답과 비교 | 경로 변수 `id`, 본문 없음 | `CommonResponse<DatasetDescribe>` |

- 파일 업로드: `Content-Type`을 직접 지정하지 않습니다(브라우저·Axios가 boundary를 만듭니다).
- 업로드 한도: 파일당·요청당 250MB. 요청 전체 크기로 재기 때문에 파일은 250MB보다 조금 작아야 합니다.
- `/convert`와 `/dataset/{id}/describe`는 AI 호출 때문에 1~2분 이상 걸릴 수 있습니다.
  `/convert`는 그림마다 한 번, 그리고 뜻이 갈리는 수식 기호가 있는 쪽마다 한 번 AI를 부릅니다(AI 키가 있을 때만).
  AI 시간 한도가 지나면 남은 그림·수식은 AI 없이 처리하고, 그 쪽의 `notices`에 `level: "error"`로 알립니다.
  Backend의 대기 시간이 끝난 뒤에도 Core가 계속 AI를 부르며 요금을 쓰지 않게 하려는 것입니다.
  - 한도 = Backend 대기 시간(`HEARING_NOTE_CORE_TIMEOUT_SECONDS`, 기본 600초) − AI 호출 하나의 최악 시간(250초). 기본값이면 350초(5분 50초)입니다.
    다만 한도는 60초보다 짧아지지 않습니다. 그래서 대기 시간을 310초보다 짧게 잡으면 아래 '대기 시간 안에 끝남'이 보장되지 않습니다.
    Core도 같은 환경변수를 읽으므로, 이 값을 바꾸면 Backend와 Core에 **같은 값**을 넣어 주세요.
  - 한도 직전에 보낸 AI 호출은 끝까지 기다립니다. 그림 호출 하나는 최대 120초 × 2번(처음 + 다시 시도 1번)이라,
    마지막 호출이 가장 오래 걸려도 Backend 대기 시간 안에 끝납니다. (AI 호출 시간만 센 것이고, 아주 큰 PDF는 PDF 읽기 시간이 더해집니다)
- `/results/{job}/html`의 결과 파일은 만든 지 하루(24시간)가 지나면 지웁니다(다음 변환 때). 지운 뒤에는 404 `NOT_FOUND`입니다.

### 3.1 스키마

**Provider**

```json
{ "provider": "Claude", "ai_enabled": true }
```

`provider`는 `"Claude"` 또는 `"AI 없음(기본 안내)"`입니다.

**ConvertResponse**

```json
{
  "job": "3f2a9c01be",
  "provider": "AI 없음(기본 안내)",
  "result": {
    "lecture": "자료구조 5주차 정렬",
    "n_pages": 3, "n_tables": 1, "n_figures": 2, "n_formulas": 1, "n_decorations": 1,
    "filtered": [ { "reason": "여러 쪽에 반복되는 배경·로고", "count": 1, "pages": [1, 2, 3] } ],
    "report_to": "",
    "pages": [
      {
        "number": 1,
        "title": "정렬 알고리즘 비교",
        "tables": [
          {
            "no": 1, "title": "알고리즘별 실행 시간",
            "summary": "3행 3열 표입니다. ...",
            "row_header": true, "is_large": false,
            "sentences": ["버블 정렬: 평균 412, 최악 800"],
            "rows": [["알고리즘", "평균", "최악"], ["버블 정렬", "412", "800"]]
          }
        ],
        "figures": [
          {
            "no": 1, "kind": "막대그래프",
            "summary": "퀵 정렬이 가장 빠름", "detail": "가로축은 ...",
            "caption": "그림 1. 실행 시간", "inner_text": ["412", "버블"],
            "data": [["알고리즘", "ms"], ["버블", "412"]], "data_source": "label",
            "evidence": ["..."], "evidence_dropped": 0, "note": null, "warn": ["500"], "checks": [],
            "img": "data:image/png;base64,....", "same_as": null, "based_on": null, "changes": ""
          }
        ],
        "formulas": [
          {
            "no": 1, "source": "T(n) = O(n^2)", "latex": "T(n) = O(n^2)",
            "reading": "티 엔은 ...", "mathml": "<math ...>...</math>",
            "unknown": [], "ok": true, "choices": [], "chosen_by": "rule"
          },
          {
            "no": 2, "source": "|A| = 3", "latex": "|A| = 3",
            "reading": "A 의 원소 개수 이퀄 3", "mathml": "<math ... alttext=\"A 의 원소 개수 이퀄 3\">...</math>",
            "unknown": [], "ok": true, "chosen_by": "context",
            "choices": [
              {
                "symbol": "|A|", "neutral": "절댓값 A",
                "candidates": [
                  { "meaning": "절댓값", "part": "절댓값 A", "reading": "절댓값 A 이퀄 3" },
                  { "meaning": "원소 개수", "part": "A 의 원소 개수", "reading": "A 의 원소 개수 이퀄 3" },
                  { "meaning": "행렬식", "part": "A 의 행렬식", "reading": "A 의 행렬식 이퀄 3" }
                ],
                "chosen": 1, "chosen_by": "context",
                "evidence": "유한집합 A의 원소 개수를", "reason": ""
              }
            ]
          }
        ],
        "decorations": [
          { "no": 1, "kind": "사진", "summary": "공장 생산 라인 사진", "detail": "...", "warn": [],
            "same_as": null, "img": "data:image/png;base64,...." }
        ],
        "notices": [
          { "level": "error", "message": "표를 찾는 중에 오류가 나서 이 쪽의 표를 찾지 못했습니다.", "items": [] },
          { "level": "check", "message": "수식처럼 보이지만 잘린 조각이라 읽지 않은 줄이 있습니다. ...", "items": ["(Δt"] }
        ]
      }
    ]
  }
}
```

- `rows`와 `data`의 첫 행은 머리글입니다. `row_header`가 true이면 각 행의 첫 칸이 행 머리글입니다.
- `sentences`(표)는 표를 행마다 한 문장으로 바꾼 것입니다. 화면은 "한 줄씩 문장으로 듣기"와 "표 전체 듣기" 단추(읽어주기를 켰을 때만)에 씁니다. 그림의 값 표(`data`)는 화면과 내려받기 HTML이 직접 한 줄씩 글로 만듭니다("값을 하나씩 읽으면", "값 전체 듣기").
- `warn`: 설명에 나왔지만 원본 글에서 찾지 못한 숫자 목록입니다. 화면에 "확인 필요"로 표시합니다.
  원본은 그 쪽의 글, 그림 속 글자, 캡션, 그리고 AI에게 함께 준 앞뒤 쪽 글(각 앞 700자)입니다.
- 그림의 `evidence`: AI가 설명의 근거로 옮겨 적은 문장 중, AI에게 준 글(강의 제목, 이 쪽과 앞뒤 쪽 글, 캡션, 그림 속 글자)에서
  Core가 실제로 찾은 것만 들어갑니다(띄어쓰기·따옴표 차이는 같게 보고, 띄어쓰기를 뺀 길이가 네 글자가 안 되거나 300자를 넘는 것은 근거로 치지 않음).
  원본은 하나씩 따로 보므로, 두 원본에 걸친 문장(강의 제목 끝 + 쪽 글 앞)은 근거가 아닙니다.
- `evidence_dropped`: AI가 근거라고 들었지만 그 글에서 찾지 못해 뺀 문장 수입니다. 0보다 크면 화면에 "확인 필요"로 표시합니다.
- `data_source`: `data` 값을 얻은 방법입니다. AI의 답을 그대로 쓰지 않고 Core가 원본(그 쪽의 글, 그림 속 글자, 캡션)과 대조해 정합니다.
  - `"label"`: 값 표의 숫자(첫 열의 가로축·항목 숫자 포함)가 모두 원본에 있고, 원본보다 더 여러 번 쓰인 숫자가 없습니다. (그림에 적힌 숫자를 옮긴 값)
  - `"estimate"`: 원본에서 확인하지 못한 숫자가 있거나, 원본보다 여러 번 쓰인 숫자가 있습니다. (AI가 그래프를 보고 어림한 값, 또는 다른 칸의 숫자를 옮겼을 수 있는 값)
  - `"image"`: 글자 정보가 없는 이미지(스캔·캡처한 표나 그래프)에서 AI가 읽어 옮긴 값입니다. 대조할 원본 글자가 없어 확인하지 못했습니다.
    숫자가 없는 표(글로 된 표)도 칸을 옮겼으면 이 값입니다.
  - `"none"`: 값 칸(첫 열을 뺀 칸)에 숫자가 없습니다.
- 글자 정보가 없는 이미지에서는 설명 글과 `data`의 숫자를 AI가 이미지에서 먼저 받아 적은 글자와 대조합니다. 받아 적지도 않은 숫자만 `warn`에 들어가고,
  원본으로 확인하지 못했다는 안내가 `note`에 붙습니다.
  - 한계: 받아 적은 글자와 설명은 같은 AI 답에서 나오므로, AI가 **잘못 읽은** 숫자는 양쪽에 똑같이 적혀 잡히지 않습니다. `"image"`는 확인했다는 뜻이 아닙니다.
  - 그림 영역 안에 글자 정보가 조금이라도 있으면(쪽 번호 등) 이 방식을 쓰지 않고 원본 글자와만 대조합니다.
- 표를 찍거나 캡처한 이미지는 `kind`가 `"표"`이고, `data`에 표의 모든 칸이 들어갑니다(합쳐진 칸은 걸친 줄·열마다 되풀이, 머리글이 없으면 첫 행이 빈 글자).
- `checks`: 설명 글과 값 표가 서로 맞지 않는 점을 적은 한국어 문장 목록입니다. 예: 설명에서 말한 "가장 큰 항목"이 값 표의 최댓값과 다를 때, 원그래프의 % 합이 100과 크게 다를 때. 화면에 "확인 필요"로 표시합니다.
  AI가 '그림에 적힌 숫자를 옮겼다'(`label`)고 한 값 표에 원본보다 더 여러 번 쓰인 숫자가 있으면
  "값 표에 숫자 …이(가) 원본 글자보다 많이 들어 있습니다. 다른 선이나 축의 숫자를 옮겼을 수 있으니 원본 그림과 대조해 주세요."도 들어갑니다(글자 없는 이미지는 빼고).
- `note`: AI를 쓰지 못했을 때, 또는 글자 정보가 없는 이미지라 원본과 대조하지 못했을 때의 안내 문장입니다. 없으면 `null`.
- `unknown`: 읽기 규칙에 없는 수식 기호 목록. PDF 글꼴 문제로 깨져 뽑힌 글자 덩이도 `"𝑉𝑉𝑉(글꼴 문제로 깨진 글자)"` 모양으로 여기에 넣어 그 수식 옆에 '확인 필요'로 보입니다(2026-11-23 추가). `ok`가 false이면 수식 자동 변환 실패입니다.
- `choices`: 수식에서 **뜻이 갈리는 자리**(`|A|`, `≡`, `∼` 등) 목록입니다. 없으면 빈 목록입니다. 자리와 후보는 `docs/수식_읽기_규칙.md` 9절에 있습니다.
  - `symbol`: 뜻이 갈리는 기호. `neutral`: 그 자리의 기본(중립) 읽기.
  - `candidates`: 후보 목록. `meaning`(뜻 이름), `part`(그 자리의 읽기), `reading`(이 후보로 읽은 수식 전체).
    **후보 문장은 모두 Core의 규칙 사전이 만듭니다.** AI는 후보 중에서 고르기만 하고 문장을 쓰지 않습니다.
  - `chosen`: 고른 후보의 순서(0부터). 고르지 못했으면 `null`이고, 수식의 `reading`은 기본 읽기입니다.
  - `chosen_by`: `"context"`(이 쪽의 글을 보고 AI가 고름) 또는 `"neutral"`(고르지 못함).
  - `evidence`: 고른 근거로 쪽 글에서 그대로 옮긴 구절입니다. Core가 쪽 글에 실제로 있는지 확인한 것만 들어갑니다.
    쪽 글에 없는 구절이면 고른 것을 버리고 `chosen`은 `null`이 됩니다. 네 글자가 안 되는 것, 그 쪽의 수식 안에 통째로
    들어 있는 글자, 100자를 넘는 것도 근거로 치지 않습니다(길이는 띄어쓰기를 빼고 셉니다).
  - `reason`: 고르지 못한 이유(한국어 문장)입니다. 예: AI 키 없음, AI가 "모름"이라고 답함, 근거를 쪽 글에서 찾지 못함, AI 호출 실패.
- 수식의 `chosen_by`: `"rule"`(뜻이 갈리는 자리가 없어 규칙만으로 읽음), `"context"`(모든 자리를 맥락으로 고름),
  `"neutral"`(고르지 못한 자리가 있음). 화면은 `"context"`인 자리에 "맥락으로 고름"과 근거 구절을,
  `"neutral"`인 자리에 "확인 필요"와 이유를 보여 주고, 다른 후보는 `<details>` 안에 둡니다.
- 수식의 `reading`은 최종 읽기이고 `mathml`의 `alttext`도 같습니다. `mathml`의 구조는 무엇을 골라도 같습니다.
- AI는 뜻이 갈리는 자리가 있는 쪽마다 한 번만 부릅니다. 호출이 실패하면 그 쪽의 `notices`에 `level: "error"`로도 알립니다.
  다시 해도 안 될 실패(틀린 키, 권한 없음, 틀린 모델 이름, 연결 안 됨)가 한 번 나면 그 변환에서는 남은 쪽을 더 부르지 않고,
  그런 쪽마다 같은 이유로 알립니다. 쪽에 글이 없으면 부르지 않습니다.
- `same_as`: 앞에서 나온 그림과 똑같은 그림이면 처음 나온 곳 `{ "page": 쪽 번호, "no": 그림 번호 }`, 아니면 `null`.
  이때 Core는 AI를 다시 부르지 않고 처음 설명을 그대로 다시 씁니다. 화면은 "n쪽 그림 m과 같은 그림입니다"를 알리고 설명 전체를 그 자리에도 보여 줍니다.
- `based_on`: 같은 원본 이미지(PDF 안의 같은 이미지) 위에 표시(화살표, 강조 상자, 선)를 더했거나 크기·자리만 바뀌어서
  잘라 낸 그림이 앞 그림과 다를 때, 그 원본으로 처음 설명한 그림 `{ "page": 쪽 번호, "no": 그림 번호 }`. 아니면 `null`.
  이때 Core는 처음 그림의 설명을 AI에게 함께 주고 달라진 점을 먼저 말하게 합니다. 화면은 "n쪽 그림 m과 같은 원본 그림을 쓴 그림입니다"와
  처음 설명으로 가는 링크를 보여 줍니다. 표시까지 똑같은 그림은 `same_as`로 알리며, 둘이 함께 채워질 수도 있습니다
  (`same_as`는 똑같은 그림이 처음 나온 곳, `based_on`은 같은 원본으로 처음 설명한 그림). 도형으로 그린 그림에는 채우지 않습니다.
  AI 키가 없거나 AI 설명이 실패해도 `based_on`은 채웁니다. 처음 그림의 AI 설명이 실패했으면 그 그림은 기준으로 쓰지 않습니다.
- `changes`: `based_on` 그림과 달라진 점(AI가 이 그림에서 보이는 것만 쓴 문장). 없으면 빈 글자입니다.
  `warn`의 숫자 대조에 함께 들어갑니다(원본에 없는 숫자는 "확인 필요").
- `decorations`: AI가 장식(로고·배경·꾸밈 사진)으로 판단한 그림입니다. 버리지 않고 한 줄 설명으로 남깁니다.
  제목(h3)을 만들지 않고 쪽 끝 목록으로 보여 줍니다. 번호는 문서 전체에서 1부터 셉니다. `n_decorations`는 그 개수입니다(`n_figures`에는 들어가지 않음).
  `warn`은 그림과 같이 원본에 없는 숫자, `detail`은 장식 판단이 틀렸을 때를 위해 남긴 AI의 자세한 설명입니다.
  같은 장식 그림이 다시 나오면 `same_as`(장식 그림 번호)를 채우고 `img`는 빈 글자입니다(이미지를 다시 싣지 않음).
- 같은 그림을 다시 쓸 때도 `warn`·`data_source`·`checks`는 그 쪽의 글로 다시 대조합니다. AI 설명이 실패한 결과는 다시 쓰지 않습니다.
- `notices`: 그 쪽에서 빠졌거나 확인이 필요한 것입니다. 조용히 넘어가지 않기 위해 둡니다.
  - `level: "error"`: 오류가 나서 처리하지 못했습니다(예: 표 찾기 실패, 그림의 AI 설명 실패). 화면에 "처리하지 못함"으로 보여 줍니다.
    메시지 끝에 사용자가 할 일("원본 PDF의 이 쪽을 직접 확인해 주세요.")이 들어 있습니다.
  - `level: "limit"`: 변환 시간 한도를 넘어 AI 없이 처리한 그림·수식이 있습니다(오류가 아님). 메시지는 짧고(예: "그림 35, 그림 36:
    변환 시간 한도를 넘어 AI 설명 없이 그림 속 글자만 보여 드립니다. …"), 이유와 할 일은 `ai_time_limit`에 한 번만 있습니다.
    화면에 "AI 설명 없음"으로 보여 줍니다. 2026-11-26 추가 (예전에는 `"error"`로 쪽마다 긴 안내를 되풀이했습니다)
  - `level: "check"`: 확인이 필요합니다. `items`에 원문이 들어 있습니다. 지금 쓰는 경우는 셋입니다.
    - 수식처럼 보이지만 잘린 조각이라 읽지 않은 줄
    - 줄 앞의 `-`·`√`가 글머리표인지 수식 기호인지 판단하지 못해 마이너스·루트로 읽은 수식 줄
      (같은 쪽의 목록 배치와 글꼴로 판단하는데, 둘 중 하나만 맞을 때)
    - PDF 글꼴 문제로 서로 다른 글자가 같은 글자로 적혀 깨져 뽑힌 곳 (`items` 예: `"𝑉𝑉𝑉"`, 원래는 `Var`). 2026-11-20 추가
      (한 글꼴 조각 안에서 같은 영어·수학 글자가 3개 이상 이어지는데 글자 모양 번호가 모두 다른 덩이를 찾음)
- `filtered`: 규칙으로 거른 그림의 이유, 개수, 나온 쪽(`pages`)입니다(문서 전체, 많은 순). 개수는 **서로 다른 그림 수**입니다.
  같은 로고가 50쪽에 나오거나 글자마다 같은 무늬 이미지가 깔려 있어도 1개로 셉니다. 이유는 "작은 이미지(아이콘·로고, 작은 수식 그림일 수도 있음)", "몇 픽셀짜리 무늬를 늘려 붙인 것",
  "여러 쪽에 반복되는 배경·로고", "글을 두른 글상자", "쪽 전체를 덮는 배경 도형"입니다. 밑줄·글머리표 같은 작은 도형은 세지 않습니다.
- `pages`에는 표·그림·수식·장식 그림·알림이 하나라도 있는 쪽만 들어갑니다.
- `glossary`: 용어 읽기 도우미. 스크린리더가 잘못 읽기 쉬운 영어 약어·그리스 문자의 읽는 법과 뜻입니다(문서 전체, 처음 나온 순서, 최대 60개).
  - `source`: `dict`=규칙 사전, `ai`=사전에 없는 약어를 AI가 강의 맥락으로 붙임, `spell`=글자를 하나씩 읽은 것(뜻 없음, 3글자 이하만).
  - AI는 사전에 없는 약어가 있을 때만 **강의 하나에 한 번** 부릅니다. 키가 없으면 부르지 않습니다.
  - `glossary_notice`: AI 호출이 실패해 뜻을 붙이지 못했을 때 그 이유(없으면 `null`). 화면에 "확인 필요"로 보여 줍니다.
  - 쪽의 `terms`: 그 쪽에 나온 용어(`glossary`의 `term`). 쪽 맨 앞에 "이 쪽의 용어: RNN(알엔엔)"으로 보여 줍니다.
- 쪽의 `title`은 그 쪽 위쪽의 가장 큰 글자 줄입니다. 여러 쪽의 위·아래 끝에 되풀이되는 머리말·꼬리말은 제목으로 쓰지 않고,
  글자 줄이 없으면 `"N쪽"`입니다. 표의 `title`은 캡션에서 `표 N.`을 뗀 것이고, 캡션이 없으면 쪽 제목, 그것도 없으면 `"제목 없는 표"`입니다.
  (2026-11-26 변경. 예전에는 쪽 글자 흐름의 첫 줄이 쪽 제목이었고, 캡션 없는 표는 늘 `"제목 없는 표"`였습니다)
- `ai_time_limit`: 변환 시간 한도를 넘어 AI 없이 처리한 그림·수식이 있으면 `{ "message": 이유와 할 일, "pages": [쪽 번호] }`,
  없으면 `null`입니다. 화면 맨 위에 한 번 알립니다. 2026-11-26 추가 항목이라 없으면 `null`로 봅니다.
  AI(그림 설명, 수식 뜻 고르기)는 한꺼번에 4개까지 부릅니다. 같은 원본 이미지를 앞에서 설명했으면, 뒤 그림의 AI 설명이
  실패해도 앞 설명을 옮기고 `note`에 더해진 표시를 확인하지 못했다고 적습니다(이때는 쪽 알림을 내지 않습니다).
- `report_to`: 표·그림·수식마다 있는 "오류 신고" 메일 링크의 받는 주소입니다. Core 환경변수 `HEARING_NOTE_REPORT_EMAIL`에서 오고,
  넣지 않았거나 메일 주소 모양이 아니면 빈 글자입니다. 빈 글자면 받는 사람 없이 메일 창이 열립니다(`mailto:?subject=…`).
  이때 화면과 내려받기 HTML은 맨 위에 "받는 사람을 적어 보내 달라"는 안내를 한 번 보여 줍니다.
  메일 본문(`body`)에는 "틀린 곳:" 칸과 화면에 나온 내용(표·그림은 요약, 수식은 읽기. 300자까지)을 미리 적습니다. (2026-11-26 추가)
  화면과 내려받기 HTML이 같은 값을 씁니다. 2026-11-26 추가 항목이라 없으면 빈 글자로 봅니다.
- `n_decorations`, `filtered`, `same_as`, `decorations`, `notices`는 2026-11 추가 항목입니다. 없으면 0, 빈 목록, `null`로 봅니다.
  그림의 `based_on`, `changes`도 2026-11 추가 항목입니다. 없으면 `null`, 빈 글자로 봅니다.
  수식의 `choices`, `chosen_by`도 2026-11 추가 항목입니다. 없으면 빈 목록, `"rule"`로 봅니다.
  그림의 `evidence_dropped`도 2026-11 추가 항목입니다. 없으면 0으로 봅니다.
  `glossary`, `glossary_notice`, 쪽의 `terms`도 2026-11 추가 항목입니다. 없으면 빈 목록, `null`, 빈 목록으로 봅니다.
- 그림 설명도 수식과 같이, 다시 해도 안 될 실패(틀린 키, 권한 없음, 틀린 모델 이름, 연결 안 됨)가 한 번 나면 그 변환에서는
  남은 그림에 AI를 더 부르지 않습니다. 그런 그림은 `note`에 이유를 적고, 그 쪽의 `notices`에 `level: "error"`로 알립니다.

**DatasetList**

```json
{
  "total": 100, "provider": "Claude",
  "groups": [
    { "kind": "꺾은선그래프", "items": [ { "id": "34872", "title": "연도별 ...", "category": "경제" } ] }
  ]
}
```

**DatasetDetail**

```json
{
  "provider": "Claude",
  "item": {
    "id": "34872", "kind": "꺾은선그래프", "title": "연도별 ...", "category": "경제",
    "description": "사람이 쓴 자세한 설명", "summary": ["한 줄 요약"],
    "table": [["연도", "값"], ["2020", "10"]]
  },
  "nav": { "prev": "34871", "next": null }
}
```

**DatasetDescribe**

```json
{
  "error": null,
  "ai": { "kind": "꺾은선그래프", "summary": "...", "detail": "...", "data": [["연도", "값"]], "note": null },
  "score": { "value_recall": 0.75, "kind_ok": true, "found": ["10"], "missed": ["12"], "extra_numbers": ["99"] }
}
```

- AI 키가 없으면 `error`에 안내 문장이 들어가고 `ai`와 `score`는 `null`입니다(HTTP 200).
- `value_recall`은 0~1 사이 숫자이고, 정답 값이 없으면 `null`입니다.

## 4. 응답 포맷

> **확인 필요:** 서비스가 지정한 CommonResponse의 정확한 필드를 아직 받지 못했습니다.
> 아래는 임시 형식이며, Backend의 `CommonResponse` 클래스 한 곳만 고치면 바뀌도록 만들었습니다.

- 성공 응답 필드: `data`

```json
{ "success": true, "code": "OK", "message": "정상 처리되었습니다.", "data": { } }
```

- 예외 응답 필드: `payload` (추가 정보가 없으면 `null`)

```json
{ "success": false, "code": "PDF_READ_FAILED", "message": "PDF를 읽지 못했습니다.", "payload": null }
```

| HTTP 상태 | code | 뜻 |
|---|---|---|
| 400 | `INVALID_REQUEST` | PDF 파일이 없거나 PDF가 아님, 경로 변수 형식 오류, 허용하지 않는 메서드·형식 |
| 401 | `UNAUTHORIZED` | Bearer 토큰 없음 |
| 404 | `NOT_FOUND` | 결과 파일(하루가 지나 지운 것 포함)이나 차트가 없음 |
| 413 | `FILE_TOO_LARGE` | 250MB 초과 |
| 422 | `PDF_READ_FAILED` | PDF를 읽지 못함 |
| 502 | `CORE_ERROR` | Core가 꺼져 있거나 오류를 돌려줌 |
| 504 | `CORE_TIMEOUT` | Core 응답이 제한 시간을 넘김 |
| 500 | `INTERNAL_ERROR` | 그 밖의 오류 |

- 파일 응답(`/results/{job}/html`, `/dataset/{id}/image`)은 성공하면 파일 그대로, 실패하면 위 예외 응답(JSON)입니다.

## 5. Core 연동

- Core URL 설정 키: 환경변수 `HEARING_NOTE_CORE_URL` (기본값 `http://127.0.0.1:8000`)
- 제한 시간 설정 키: 환경변수 `HEARING_NOTE_CORE_TIMEOUT_SECONDS` (기본값 600). 요청을 보낸 뒤 Core의 응답을 기다리는 시간입니다.
- 호출 방식: **WebClient** (PDF 변환이 오래 걸리는 요청이라서)
- 호출 경로: Backend 경로의 Base URL 자리에 `/v1`을 넣은 것과 같습니다.

| Backend 경로 | Core 경로 |
|---|---|
| `GET /provider` | `GET /v1/provider` |
| `POST /convert` | `POST /v1/convert` |
| `GET /results/{job}/html` | `GET /v1/results/{job}/html` |
| `GET /dataset` | `GET /v1/dataset` |
| `GET /dataset/{id}` | `GET /v1/dataset/{id}` |
| `GET /dataset/{id}/image` | `GET /v1/dataset/{id}/image` |
| `POST /dataset/{id}/describe` | `POST /v1/dataset/{id}/describe` |
| (상태 확인용) | `GET /health` → `{"status": "ok"}` |

- Core의 성공 응답: 3.1의 스키마 JSON 그대로(감싸지 않음). Backend가 `data`에 담습니다.
- Core의 예외 응답: 위 표와 같은 HTTP 상태 + `{"code": "PDF_READ_FAILED", "message": "PDF를 읽지 못했습니다."}`.
  Backend는 `code`와 `message`를 그대로 옮겨 예외 응답을 만듭니다.
  Core는 모든 오류를 이 모양으로 보냅니다. 이 모양이 아닌 오류를 받으면 Backend는 502 `CORE_ERROR`로 바꿉니다.
- 인증을 켠 경우(`HEARING_NOTE_REQUIRE_AUTH=true`) 토큰 검사가 먼저이므로, 없는 주소라도 토큰이 없으면 401입니다.

## 6. 확인 필요 (추측하지 않고 열어 둔 것)

- 공통 응답(CommonResponse)의 정확한 필드 (4장의 형식은 임시입니다)
- 최종 메뉴·주소, 로그인 토큰을 누가 검증하는지, 브라우저에 토큰이 저장되는 이름
- Core가 쓰는 라이브러리 중 대표 의존성에 없는 것(PDF를 읽는 PyMuPDF, Claude를 부르는 `anthropic`)을 그대로 써도 되는지
- 외부 AI API(Anthropic의 Claude API)를 Core에서 직접 불러도 되는지, 아니면 다른 경로를 거쳐야 하는지
