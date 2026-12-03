# Core (파이썬 · FastAPI)

강의자료 PDF에서 표·그림·수식을 찾아 스크린리더로 듣기 좋은 설명을 만드는 부분입니다.
Backend만 Core를 부릅니다. 브라우저(Frontend)는 Core를 직접 부르지 않습니다.

## 필요한 것

- Python 3.11.x (3.12는 안 됩니다)
- Poetry

```bash
py -3.11 -m pip install --user poetry
```

## 설치 · 테스트 · 실행

`core` 폴더에서 실행합니다. (Mac/Linux는 `py -3.11 -m poetry` 대신 `poetry`)

```bash
py -3.11 -m poetry install
```

```bash
py -3.11 -m poetry run pytest
```

```bash
py -3.11 -m poetry run uvicorn app.main:app --host 127.0.0.1 --port 8000
```

- 켜졌는지 확인: http://127.0.0.1:8000/health
- 자동으로 만들어지는 API 설명서: http://127.0.0.1:8000/docs
- 주소와 응답 모양은 저장소 맨 위의 `API_SPEC.md`에 있습니다.

## 폴더 구조

```
pyproject.toml, poetry.lock   필요한 라이브러리 목록과 정확한 버전
app/
  main.py                     서버 시작점
  config.py                   폴더 위치, 환경변수 읽기
  errors.py                   오류 응답을 {code, message} 한 가지 모양으로
  routers/                    주소만 정의 (convert.py, dataset.py)
  schemas/                    요청·응답 모양 (Pydantic)
  services/                   실제 일을 하는 곳
    pdf_extract.py              PDF에서 표·그림·글자 뽑기: 쪽마다 아래 부품을 차례로 부르는 extract()
    pdf/                        pdf_extract.py가 쓰는 부품 (역할별로 나눔)
      models.py                   뽑은 결과의 모양 (Page, Table, Figure, Formula)
      page_text.py                글 줄 읽기, 띄어쓰기 되살리기, 머리말·꼬리말, 쪽 제목
      tables.py                   표 찾기, 칸 글자 읽기, 차트·도식 가르기, 색칠한 바둑판 표
      figures.py                  그림 찾기·거르기, 범례·축 눈금 합치기, 그림 속 글자, PNG로 자르기
      formula_lines.py            수식 글줄의 바탕: 위·아래첨자, 도형으로 그린 괄호·근호, 글자 위치
      formulas.py                 수식 찾기: 분수 다시 묶기, 낱글자 줄 모으기, 수식 이름, 깨진 글꼴 알림
      geometry.py, common.py      영역 거리·겹침 계산, 함께 쓰는 기준값
    table_describe.py           표 요약·문장 만들기 (AI 없음)
    math_describe.py            수식 → 한국어 읽기 + MathML, 뜻이 갈리는 자리의 후보 (AI 없음)
    math_context.py             뜻이 갈리는 자리를 쪽 글을 보고 후보 중에서 고르기 (Claude API / 키가 없으면 기본 읽기)
    figure_describe.py          그래프 설명 (Claude API / 키가 없으면 기본 안내)
    glossary.py                 용어 읽기 도우미: 약어·그리스 문자의 읽는 법과 뜻 (사전, 사전에 없는 약어만 Claude API / 키가 없으면 글자 읽기)
    verify.py                   원본에 없는 숫자 "확인 필요"
    pipeline.py                 전체 연결
    export_html.py              내려받기용 접근성 HTML 만들기
    aihub.py                    AI Hub 차트 데이터 읽기·채점
  templates/, static/         내려받기용 HTML의 틀과 스타일
  tools/                      일괄 평가, 비교 화면, 맥락 비교 실험, 예시 PDF 만들기 (아래 "보조 도구")
tests/                        자동 테스트
output/                       내려받기용 결과 HTML (깃허브에 올라가지 않음, 하루 지난 것은 다음 변환 때 지움)
```

## 보조 도구

```bash
py -3.11 -m poetry run python -m app.tools.run_testset
```

테스트셋(`data/testset/pdfs/`)의 PDF를 모두 변환해 `data/results/비교표.csv`(표·그림·수식을 정답표와 나란히)를 만들고,
끝나면 수식 요약(정답 수, 찾은 수, 짝지은 수, MathML 성공 수와 비율)을 화면에 찍습니다.
PDF마다 변환 결과(`(PDF 이름).json`, 이미지는 뺌)도 결과 폴더에 남고, 정답표에만 있고 이번에 돌리지 않은 파일이 있으면 알려 줍니다(파일명 오타 찾기).
다른 폴더로 돌리려면 `--pdfs (PDF 폴더) --out (결과 폴더)`를, 다른 정답표를 쓰려면 `--answers (정답표 csv)`를 붙입니다. 정답표 적는 법과 수식 짝짓기·성공 기준은 `data/README.md`에 있습니다.

```bash
py -3.11 -m poetry run python -m app.tools.review_run (PDF 또는 PDF 폴더) --out (결과 폴더) --effort high
```

PDF를 실제로 변환하고 `(PDF 이름)_비교.html`을 만듭니다. 쪽마다 원본(AI가 받은 그림, 수식이 있던 자리, 쪽 전체 이미지) 옆에
요약·자세히·값 표·읽기 문장·뜻 고르기 결과와 그 항목의 Claude 호출 시간·토큰·비용을 나란히 보여 줘서, 사람이 맞는지 틀린지 대조할 수 있습니다.
맨 위 '먼저 확인할 것'에 확인 필요 숫자, 설명과 값 표가 맞지 않는 곳, 뜻을 고르지 못한 수식, 오류 알림을 모읍니다.
`--effort`를 주면 모든 Claude 호출을 그 effort로 부릅니다(주지 않으면 코드에 적힌 값). 호출마다 기록은 `호출기록.csv`, PDF별 합계는 `요약.json`, 이미지를 뺀 변환 결과 글은 `(PDF 이름)_결과.json`.
결과에는 강의자료 내용이 들어 있으니 커밋하지 않습니다.

```bash
py -3.11 -m poetry run python -m app.tools.context_compare run (PDF 또는 PDF 폴더) --out ../data/results/context-비교 --max 40
py -3.11 -m poetry run python -m app.tools.context_compare score --key ../data/results/context-비교/짝_정답.csv (평가자1.csv) (평가자2.csv)
```

맥락 포함 vs 미포함 그림 설명 블라인드 비교 실험입니다(계획서 목표 "맥락 포함 설명 선호율 70% 이상"). 키 필요, 그림마다 Claude를 2번 부릅니다.
`run`은 같은 그림을 맥락 포함(서비스와 같음: 강의 제목·캡션·이 쪽과 앞뒤 쪽 글)과 미포함(그림과 그림 속 글자만)으로 설명시키고,
무작위로 A·B에 섞어(맥락 포함이 A인 문항이 절반) `평가지.html`·`평가지.csv`·`그림/`(평가자에게 줌)와 `짝_정답.csv`(주지 않음)를 만듭니다.
요약 앞의 "그림 3." 같은 번호는 두 쪽 모두 뗍니다(캡션을 본 쪽만 번호를 따라 써서 들키지 않게). 같은 원본 이미지의 앞 그림 설명은 두 쪽 모두 주지 않습니다(서비스와 다른 점).
`--seed`(기본 1)가 같으면 A·B 순서도 같습니다. `--max`는 문항 수 한도(기본 40)입니다.
평가자는 평가지.csv를 복사해 '선호' 칸에 A, B, 같음 중 하나를 적고, `score`로 맥락 포함 선호율과 평가자 일치율을 셉니다.
평가지는 엑셀에서 'CSV UTF-8'로 저장하는 것이 좋지만 'CSV (쉼표로 분리)'도 읽습니다. 평가지에서 지워진 문항, 두 번 적힌 문항, 답이 없는 문항은 따로 알려 줍니다.
`짝_정답.csv`에는 문항(그림)마다 맥락 포함·미포함 설명 각각의 원본에 없는 숫자('확인 필요') 수와 그 숫자도 들어 있어, 맥락을 넣었을 때 지어낸 숫자가 늘었는지도 볼 수 있습니다.
같은 그림은 한 번만 쓰고, AI 설명이 실패했거나 어느 한쪽이 장식 그림이라고 한 그림, 읽지 못한 PDF는 빼고 이유를 `요약.json`에 남깁니다. 결과에는 강의자료 내용이 있으니 커밋하지 않습니다.

```bash
py -3.11 -m poetry run python -m app.tools.eval_aihub 10
```

AI Hub 차트 표본(`data/charts/`)으로 AI 그래프 설명을 일괄 평가해 `data/results/aihub_평가.csv`를 만듭니다(키 필요, 요금 발생).
뒤의 숫자는 처음 몇 개만 돌릴지입니다(요금 아끼기). 빼면 전체를 돌립니다.

```bash
py -3.11 -m poetry run python -m app.tools.eval_tables
```

AI Hub 표 표본(`data/tables/`)으로 표 인식을 채점해 `data/results/표인식_평가.csv`를 만듭니다(키 필요 없음). 정답 데이터 자체의 실수도 찾아 표시합니다.
`--image 5`를 붙이면 표 인식 채점 **대신** 표 이미지 5개를 Claude로 설명하게 해서 `data/results/표이미지_평가.csv`를 만듭니다(키 필요, 요금 발생).
`--src (표본 폴더)`, `--out (결과 폴더)`로 다른 폴더를 쓸 수 있습니다. 채점 기준과 한계는 `data/README.md`의 "표 표본 채점"에 있습니다.

```bash
py -3.11 -m poetry run python -m app.tools.make_samples
```

연습용 예시 PDF 4개(각 5쪽, 숫자는 지어낸 값)와 정답표 `목록표.csv`를 `samples/강의예시/`에 만듭니다.
**주의:** PDF를 `data/testset/pdfs/`에도 복사하고, `data/testset/annotations.csv`에서 같은 파일의 줄을 지운 뒤 새로 씁니다.
그 파일들에 손으로 고친 정답이 있으면 돌리기 전에 따로 챙겨 두세요.

## 환경 변수

전체 목록은 저장소 맨 위의 `ENV.template.md`에 있습니다. 키가 하나도 없어도 실행됩니다.
(표·수식 설명은 키 없이 동작하고, 그림은 그림 속 글자만 보여 줍니다.
수식에서 뜻이 여러 가지인 기호는 키가 없으면 기본 읽기로 읽고 "확인 필요"를 붙입니다.)

## 고칠 때 주의할 점

- `services/` 안에서는 FastAPI를 import하지 않습니다. 웹과 상관없는 순수 함수로 둡니다.
- 응답 모양(`schemas/`)을 바꾸면 `API_SPEC.md`, `frontend/src/types`, `templates/result.html`을 같이 고칩니다.
- 내려받기용 HTML의 스타일(`static/style.css`)은 화면(`frontend`)의 스타일과 같은 내용입니다. 한쪽을 바꾸면 다른 쪽도 바꿉니다.
- 올라온 원본 PDF는 임시 폴더에만 두고 변환이 끝나면 지웁니다(저작권 보호).
