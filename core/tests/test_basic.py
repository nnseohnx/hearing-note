"""기본 테스트. 실행(core 폴더에서): poetry run pytest"""
import pathlib
import pytest

from app.services.table_describe import summarize, to_number
from app.services.verify import unsupported_numbers

SAMPLE = pathlib.Path(__file__).resolve().parents[2] / "samples" / "예시_정렬알고리즘.pdf"


def test_number():
    assert to_number("1,234") == 1234
    assert to_number("12.5%") == 12.5
    assert to_number("O(n)") is None


def test_table_summary():
    rows = [["지역", "2023", "2024"], ["서울", "10", "12"], ["부산", "7", "5"]]
    s = summarize(rows, "표 1. 지역별 판매량")
    assert s["row_header"] is True
    assert "2행 3열" in s["summary"] and s["title"] == "지역별 판매량"
    assert "서울" in s["summary"] and "부산" in s["summary"]
    assert s["sentences"][0] == "서울: 2023 10, 2024 12"


def test_untitled_table_uses_page_title():
    """캡션 없는 표는 쪽 제목을 이름으로 쓴다. 쪽 제목이 'N쪽'처럼 만든 이름이면 예전처럼 '제목 없는 표'."""
    rows = [["i", "x"], ["0", "0.5"], ["1", "0.6"]]
    assert summarize(rows, "", "예제 6.1 (2/2)")["title"] == "예제 6.1 (2/2)"
    assert summarize(rows, "표 2. 반복 결과", "예제 6.1")["title"] == "반복 결과"
    assert summarize(rows, "", "37쪽")["title"] == "제목 없는 표"
    assert summarize(rows)["title"] == "제목 없는 표"


def test_verify():
    assert unsupported_numbers("병합 정렬은 12ms, 버블은 500ms", "버블 412, 병합 12") == ["500"]
    assert unsupported_numbers("1,000개", "1000") == []


def test_check_data_source():
    """AI가 '그림에 적혀 있었다'고 해도, 원본에서 확인되지 않으면 어림값으로 바꾸는지."""
    from app.services.verify import check_data_source
    rows = [["알고리즘", "ms"], ["버블", "412"], ["퀵", "9"]]
    assert check_data_source("label", rows, "버블 412 퀵 9") == "label"
    assert check_data_source("label", rows, "버블 412") == "estimate"      # 9가 원본에 없음
    assert check_data_source("estimate", rows, "버블 412 퀵 9") == "estimate"
    assert check_data_source("label", [["항목", "값"], ["A", "읽을 수 없음"]], "") == "none"
    assert check_data_source("label", [], "") == "none"


def test_wrongly_copied_axis_is_not_confirmed():
    """가로축을 다른 선의 값으로 잘못 옮긴 값 표는 '원본으로 확인함'이 되지 않고, 어느 숫자가 넘치는지 알린다.
    (자료구조_01 1쪽: 가로축 1천~1만6천을 '선형 탐색' 값 2·4·8·16·32로 옮겼다. 숫자는 모두 원본에 있어서 예전에는 통과했다)"""
    from app.services.verify import check_data_source, overused_numbers
    page = "1천 2천 4천 8천 1만6천 2 4 8 16 32 선형 탐색 1 1 1 2 2 이진 탐색 12 45 180 720 2,880 버블 정렬"
    wrong = [["n", "선형", "이진", "버블"], ["2", "2", "1", "12"], ["4", "4", "1", "45"], ["8", "8", "1", "180"],
             ["16", "16", "2", "720"], ["32", "32", "2", "2,880"]]
    right = [["n", "선형", "이진", "버블"], ["1천", "2", "1", "12"], ["2천", "4", "1", "45"], ["4천", "8", "1", "180"],
             ["8천", "16", "2", "720"], ["1만6천", "32", "2", "2,880"]]
    assert check_data_source("label", wrong, page, page) == "estimate"
    assert overused_numbers(wrong, page, page) == ["16", "32"]   # 2·4·8 은 "2천" 같은 눈금에도 있어서 넘치지 않는다
    assert check_data_source("label", right, page, page) == "label"   # 쪽 글과 그림 속 글자가 같은 글을 담아도 두 번 세지 않는다
    assert overused_numbers(right, page, page) == []
    # 첫 열(항목 이름)의 숫자도 원본에 있어야 한다
    assert check_data_source("label", [["연도", "값"], ["2019", "5"]], "2020 5") == "estimate"


def test_consistency_checks():
    """설명 글과 값 표가 서로 맞지 않으면 알려 주는지."""
    from app.services.verify import consistency_checks
    rows = [["알고리즘", "ms"], ["버블", "412"], ["병합", "12"], ["퀵", "9"]]
    assert consistency_checks("막대그래프", "버블이 가장 크고 퀵이 가장 작다.", rows) == []
    wrong = consistency_checks("막대그래프", "병합 정렬이 가장 높습니다. 퀵이 가장 낮습니다.", rows)
    assert len(wrong) == 1 and "'버블'" in wrong[0]
    pie = [["항목", "비율"], ["A", "60%"], ["B", "30%"]]
    assert "90%" in consistency_checks("원그래프", "", pie)[0]
    assert consistency_checks("원그래프", "", [["항목", "비율"], ["A", "60%"], ["B", "40%"]]) == []
    # 두 칸짜리가 아닌 표(여러 계열)는 판단하지 않는다
    assert consistency_checks("막대그래프", "A가 가장 크다.", [["항목", "x", "y"], ["A", "1", "2"], ["B", "3", "4"]]) == []


def test_pipeline_runs_without_api_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    from app.services.pipeline import run
    r = run(str(SAMPLE), "테스트")
    assert r["n_tables"] == 1
    assert r["n_figures"] == 2


def _client():
    from fastapi.testclient import TestClient
    from app.main import app
    return TestClient(app)


def test_web(monkeypatch, tmp_path):
    """PDF를 올리면 결과 JSON이 오고, 내려받기용 접근성 HTML이 만들어지는지."""
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setenv("HEARING_NOTE_OUTPUT_DIR", str(tmp_path))
    c = _client()
    assert c.get("/health").json() == {"status": "ok"}
    assert c.get("/v1/provider").json() == {"provider": "AI 없음(기본 안내)", "ai_enabled": False}
    with open(SAMPLE, "rb") as f:
        res = c.post("/v1/convert", data={"lecture": "정렬"}, files={"pdf": ("a.pdf", f, "application/pdf")})
    assert res.status_code == 200
    body = res.json()
    assert body["result"]["lecture"] == "정렬"
    assert body["result"]["n_tables"] == 1 and body["result"]["n_figures"] == 2
    table = body["result"]["pages"][0]["tables"][0]
    assert table["rows"][0] and isinstance(table["row_header"], bool)

    res = c.get(f"/v1/results/{body['job']}/html")
    html = res.text
    assert res.status_code == 200 and res.headers["content-type"].startswith("text/html")
    assert "attachment" in res.headers["content-disposition"]
    assert "<h1>정렬: 표·그래프 설명</h1>" in html
    assert 'scope="col"' in html and "<caption>" in html
    assert "<style>" in html and "/static/" not in html   # 파일 하나로 열려야 한다


def test_report_links_use_configured_email(monkeypatch, tmp_path):
    """HEARING_NOTE_REPORT_EMAIL 을 넣으면 결과 JSON과 내려받기 HTML의 오류 신고 링크가 그 주소로 간다."""
    c = _client()   # 먼저 불러 둔다: 처음 불러올 때 .env 를 읽어 키가 다시 들어오지 않게 (실제 Claude를 부르지 않게)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setenv("HEARING_NOTE_OUTPUT_DIR", str(tmp_path))
    monkeypatch.setenv("HEARING_NOTE_REPORT_EMAIL", " help@example.ac.kr ")
    with open(SAMPLE, "rb") as f:
        body = c.post("/v1/convert", files={"pdf": ("a.pdf", f, "application/pdf")}).json()
    assert body["result"]["report_to"] == "help@example.ac.kr"
    html = c.get(f"/v1/results/{body['job']}/html").text
    assert 'href="mailto:help@example.ac.kr?subject=' in html and 'href="mailto:?' not in html


def test_report_email_ignores_bad_value(monkeypatch, caplog):
    """비어 있거나 메일 주소 모양이 아니면 받는 사람 없이 둔다. 틀린 값은 기록에 경고하되 값은 적지 않는다."""
    from app import config
    monkeypatch.delenv("HEARING_NOTE_REPORT_EMAIL", raising=False)
    assert config.report_email() == ""
    for bad in ("nohost", "a@b", "a@b.kr?cc=x@y.kr", "a b@c.kr", "a@b.kr,c@d.kr", '"x"@b.kr'):
        monkeypatch.setenv("HEARING_NOTE_REPORT_EMAIL", bad)
        caplog.clear()
        assert config.report_email() == ""
        assert "HEARING_NOTE_REPORT_EMAIL" in caplog.text and bad not in caplog.text
    monkeypatch.setenv("HEARING_NOTE_REPORT_EMAIL", "a11y.help+note@dept.cnu.ac.kr")
    assert config.report_email() == "a11y.help+note@dept.cnu.ac.kr"


def test_uploaded_pdf_is_deleted(monkeypatch, tmp_path):
    """저작권 보호: 변환이 성공하든 실패하든 올린 원본 PDF가 서버에 남지 않아야 한다."""
    import tempfile
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setenv("HEARING_NOTE_OUTPUT_DIR", str(tmp_path / "out"))
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(work))
    c = _client()
    with open(SAMPLE, "rb") as f:
        assert c.post("/v1/convert", files={"pdf": ("a.pdf", f, "application/pdf")}).status_code == 200
    assert c.post("/v1/convert", files={"pdf": ("a.pdf", b"not a pdf", "application/pdf")}).status_code == 422
    assert list(work.rglob("*.pdf")) == []


def test_web_errors(monkeypatch, tmp_path):
    """오류는 항상 HTTP 상태 + {code, message} 모양이어야 한다. (API_SPEC.md 4장)"""
    monkeypatch.setenv("HEARING_NOTE_OUTPUT_DIR", str(tmp_path))
    c = _client()
    res = c.post("/v1/convert", data={"lecture": "x"})
    assert res.status_code == 400 and res.json()["code"] == "INVALID_REQUEST"
    res = c.post("/v1/convert", files={"pdf": ("a.txt", b"hello", "text/plain")})
    assert res.status_code == 400 and res.json()["code"] == "INVALID_REQUEST"
    res = c.post("/v1/convert", files={"pdf": ("a.pdf", b"not a pdf", "application/pdf")})
    assert res.status_code == 422 and res.json()["code"] == "PDF_READ_FAILED"
    assert c.get("/v1/results/zzz/html").json()["code"] == "INVALID_REQUEST"
    res = c.get("/v1/results/0123456789/html")
    assert res.status_code == 404 and res.json()["code"] == "NOT_FOUND"
    assert c.get("/v1/없는주소").json()["code"] == "NOT_FOUND"

    monkeypatch.setenv("HEARING_NOTE_MAX_UPLOAD_MB", "0")
    res = c.post("/v1/convert", files={"pdf": ("a.pdf", b"%PDF-1.4 ...", "application/pdf")})
    assert res.status_code == 413 and res.json()["code"] == "FILE_TOO_LARGE"


def test_ai_numbers_become_text():
    """AI가 표 값을 숫자로 줘도 글자로 통일되는지. (화면이 글자만 받는다고 가정하기 때문)"""
    from app.schemas.convert import FigureItem
    f = FigureItem.model_validate({"no": 1, "data": [["항목", "값"], ["A", 10], ["B", None]]})
    assert f.data == [["항목", "값"], ["A", "10"], ["B", ""]]


def test_ask_claude_skips_leading_thinking_block():
    """생각(thinking)을 하는 Claude 모델은 content[0]이 text가 아닌 thinking일 수 있다."""
    from types import SimpleNamespace as Block
    from app.services.figure_describe import _first_text_block
    content = [Block(type="thinking", thinking="", signature="abc"),
               Block(type="text", text='{"summary": "ok"}')]
    assert _first_text_block(content) == '{"summary": "ok"}'


def test_ai_path_with_fake_response(monkeypatch):
    """API 키가 있을 때의 흐름을 가짜 응답으로 확인 (실제 요금 없음)."""
    import app.services.figure_describe as fd
    monkeypatch.setenv("ANTHROPIC_API_KEY", "fake")
    fake = '{"seen": ["버블", "412"], "decorative": false, "kind": "막대그래프", "summary": "퀵 정렬이 가장 빠름", ' \
           '"detail": "버블 412ms, 퀵 9ms.", "data": [["알고리즘","ms"],["버블","412"]], ' \
           '"data_source": "label", "evidence": []}'
    monkeypatch.setattr(fd, "_ask_claude", lambda png, prompt: fake)
    d = fd.describe(b"", {"lecture": "", "cur": "", "prev": "", "next": ""}, ["412"], "")
    assert d["kind"] == "막대그래프" and d["data"][1] == ["버블", "412"]
    # seen 은 글자 없는 이미지의 숫자 대조에 쓰도록 남겨 두고, 결과에서는 pipeline 이 뺀다 (test_report 의 이미지 표 시험)
    assert d["data_source"] == "label" and d["seen"] == ["버블", "412"]


def test_ai_failure_falls_back_with_korean_reason(monkeypatch):
    """Claude 호출이 실패해도 변환은 멈추지 않고, 이유를 한국어로 알려 주는지."""
    import anthropic, httpx2
    import app.services.figure_describe as fd
    monkeypatch.setenv("ANTHROPIC_API_KEY", "fake")
    ctx = {"lecture": "", "cur": "", "prev": "", "next": ""}

    def bad_key(png, prompt):
        res = httpx2.Response(401, request=httpx2.Request("POST", "https://api.anthropic.com/v1/messages"))
        raise anthropic.AuthenticationError("invalid x-api-key", response=res, body=None)
    monkeypatch.setattr(fd, "_ask_claude", bad_key)
    d = fd.describe(b"", ctx, ["412", "버블"], "그림 1")
    assert d["summary"] == "그림 1" and "API 키가 올바르지 않습니다" in d["note"]

    monkeypatch.setattr(fd, "_ask_claude", lambda png, prompt: "JSON이 아닌 답")
    d = fd.describe(b"", ctx, [], "")
    assert "Claude의 답을 읽지 못했습니다" in d["note"]


def test_ask_claude_request_shape(monkeypatch):
    """Claude에게 보내는 요청 모양 확인: 그림 + 글, JSON 모양 지정, 거절·잘림 처리. (실제 호출 없음)"""
    from types import SimpleNamespace as NS
    import anthropic
    import pytest
    import app.services.figure_describe as fd
    sent = {}

    class FakeMessages:
        def __init__(self, stop_reason):
            self.stop_reason = stop_reason

        def create(self, **kwargs):
            sent.update(kwargs)
            return NS(stop_reason=self.stop_reason,
                      content=[NS(type="thinking", thinking=""), NS(type="text", text='{"summary": "ok"}')])

    def fake_client(stop_reason):
        return lambda **kwargs: NS(messages=FakeMessages(stop_reason))

    monkeypatch.delenv("CLAUDE_MODEL", raising=False)
    monkeypatch.setattr(anthropic, "Anthropic", fake_client("end_turn"))
    assert fd._ask_claude(b"png-bytes", "설명해 줘") == '{"summary": "ok"}'
    assert sent["model"] == fd.DEFAULT_MODEL
    image, text = sent["messages"][0]["content"]
    assert image["type"] == "image" and image["source"]["media_type"] == "image/png"
    assert text == {"type": "text", "text": "설명해 줘"}
    assert sent["system"] == fd.SYSTEM and "모르는 것은 모른다고" in sent["system"]
    schema = sent["output_config"]["format"]["schema"]
    assert schema["additionalProperties"] is False
    assert list(schema["properties"])[0] == "seen"   # 보이는 글자를 먼저 적게 한다
    assert sent["output_config"]["effort"] == "high"
    assert "changes" not in schema["properties"]   # 처음 나온 그림은 지금 모양 그대로 묻는다

    # 같은 원본 이미지의 앞 그림이 있을 때: seen → changes 순서로 먼저 적게 하고, 나머지 규칙은 같다
    assert fd._ask_claude(b"png-bytes", "설명해 줘", schema=fd.FIGURE_SCHEMA_WITH_CHANGES) == '{"summary": "ok"}'
    schema = sent["output_config"]["format"]["schema"]
    assert list(schema["properties"])[:2] == ["seen", "changes"] and schema["additionalProperties"] is False
    assert set(schema["required"]) == set(fd.FIGURE_SCHEMA["required"]) | {"changes"}
    assert sent["system"] == fd.SYSTEM and "앞 그림 설명" in sent["system"]

    monkeypatch.setattr(anthropic, "Anthropic", fake_client("refusal"))
    with pytest.raises(ValueError, match="거절"):
        fd._ask_claude(b"", "")
    monkeypatch.setattr(anthropic, "Anthropic", fake_client("max_tokens"))
    with pytest.raises(ValueError, match="잘렸"):
        fd._ask_claude(b"", "")


@pytest.mark.parametrize("lecture, filename, expected", [
    ("  자료구조 5주차 ", "a.pdf", "자료구조 5주차"),      # 적은 제목이 먼저
    ("", "통계학_01.pdf", "통계학 01"),                   # 비우면 파일 이름 (밑줄은 띄어쓰기로)
    ("", r"C:\Users\me\미적분학-1주차.PDF", "미적분학-1주차"),   # 경로는 빼고 이름만
    ("", ".pdf", "강의자료"),                             # 파일 이름도 비면 '강의자료'
    ("", "가" * 200 + ".pdf", "가" * 80),                 # 너무 긴 파일 이름은 자른다
    ("나" * 100, "a.pdf", "나" * 100),                    # 사용자가 적은 제목은 자르지 않는다
])
def test_lecture_title_defaults_to_file_name(lecture, filename, expected):
    """강의 제목을 비워 두면 '강의자료' 대신 올린 파일 이름을 제목으로 쓴다 (화면·탭 제목·오류 신고 메일에 쓰임)."""
    from app.services.pipeline import lecture_title
    assert lecture_title(lecture, filename) == expected


def test_aihub_score():
    from app.services import aihub
    item = {"numbers": ["49,012", "27,019"], "description": "남성 49,012건", "title": "2020년 규모",
            "kind": "원그래프", "folder": "원형"}
    s = aihub.score("원형 그래프. 남성 49012건, 여성 27,019건, 2020년, 합계 99", item)
    assert s["value_recall"] == 1.0 and s["kind_ok"] and s["extra_numbers"] == ["99"]


def test_aihub_table_labels():
    """값 표의 항목 이름은 값 개수와 맞는 곳(x축, y축, 범례)에서 가져온다."""
    from app.services import aihub
    # 세로 막대·꺾은선: 항목은 x축
    vertical = {"axis_label": {"x_axis": ["2019", "2020"], "y_axis": ["0", "50", "100"]},
                "axis_title": {"x_axis": "연도", "y_axis": ""}, "legend": [], "unit": "명",
                "data_label": [["10", "20"]]}
    assert aihub._table(vertical) == [["연도", "값(명)"], ["2019", "10"], ["2020", "20"]]
    # 가로 막대: 항목은 y축, x축은 눈금 숫자
    horizontal = {"axis_label": {"x_axis": ["0", "10", "20", "30", "40", "50"],
                                 "y_axis": ["스마트폰", "TV모니터", "태블릿 PC", "PC"]},
                  "axis_title": {"x_axis": "", "y_axis": "기기"}, "legend": ["2020년", "2021년"], "unit": "%",
                  "data_label": [["45.9", "26.8", "10.5", "15.3"], ["40.5", "33.1", "12.4", "14.2"]]}
    assert aihub._table(horizontal, horizontal=True) == [
        ["기기", "2020년(%)", "2021년(%)"], ["스마트폰", "45.9", "40.5"], ["TV모니터", "26.8", "33.1"],
        ["태블릿 PC", "10.5", "12.4"], ["PC", "15.3", "14.2"]]
    # 가로 막대에서 눈금 개수가 우연히 값 개수와 같아도 y축의 항목 이름을 쓴다
    horizontal["axis_label"]["x_axis"] = ["0", "20", "40", "60"]
    assert aihub._table(horizontal, horizontal=True)[1][0] == "스마트폰"
    # 원그래프: 축이 없고 항목은 범례
    pie = {"axis_label": {"x_axis": [], "y_axis": []}, "axis_title": {"x_axis": "", "y_axis": ""},
           "legend": ["개인사업자", "법인사업자"], "unit": "개", "data_label": [["338,208", "111,024"]]}
    assert aihub._table(pie) == [["항목", "값(개)"], ["개인사업자", "338,208"], ["법인사업자", "111,024"]]
    # 어디에도 맞는 이름이 없으면 순서로 적는다
    unknown = {"axis_label": {}, "legend": [], "data_label": [["1", "2"]]}
    assert aihub._table(unknown) == [["항목", "값"], ["1번째", "1"], ["2번째", "2"]]


def test_aihub_tables_match_labels():
    """실제 시범 데이터: 항목 이름이 축 눈금 숫자나 'n번째'로 채워지지 않는다."""
    from app.services import aihub
    if not aihub.load():
        pytest.skip("AI Hub 데이터 없음")
    for item in aihub.load():
        labels = [row[0] for row in item["table"][1:]]
        assert not any(label.endswith("번째") for label in labels), item["id"]
        if item["kind"] == "가로 막대그래프":
            assert not all(aihub.NUM.fullmatch(label) for label in labels), item["id"]


def test_dataset_pages(monkeypatch):
    """데이터가 있을 때만 시범 주소를 확인한다."""
    import pytest
    from app.services import aihub
    if not aihub.load():
        pytest.skip("AI Hub 데이터 없음")
    import app.services.figure_describe as fd
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    c = _client()
    listing = c.get("/v1/dataset").json()
    assert listing["total"] == len(aihub.load()) and listing["groups"][0]["items"]
    it = aihub.load()[0]
    detail = c.get(f"/v1/dataset/{it['id']}").json()
    assert detail["item"]["title"] == it["title"] and "img" not in detail["item"]
    assert detail["nav"]["prev"] is None and detail["nav"]["next"]
    res = c.get(f"/v1/dataset/{it['id']}/image")
    assert res.status_code == 200 and res.headers["content-type"].startswith("image/")
    assert c.get("/v1/dataset/999999999").status_code == 404
    assert c.get("/v1/dataset/abc").status_code == 400

    # AI 키가 없으면 오류 안내만 돌려준다.
    no_key = c.post(f"/v1/dataset/{it['id']}/describe").json()
    assert no_key["error"] and no_key["ai"] is None and no_key["score"] is None

    monkeypatch.setenv("ANTHROPIC_API_KEY", "fake")
    monkeypatch.setattr(fd, "_ask_claude", lambda png, prompt: '{"summary":"테스트","detail":"%s","data":[]}' % " ".join(it["numbers"]))
    body = c.post(f"/v1/dataset/{it['id']}/describe").json()
    assert body["error"] is None and body["ai"]["summary"] == "테스트"
    assert body["score"]["value_recall"] == 1.0


def test_overused_warning_only_for_transcribed_tables():
    """'원본보다 많이 쓰인 숫자' 경고는 AI가 '그림에 적힌 숫자를 옮겼다'(label)고 한 표에만 붙인다.
    눈금을 보고 어림한 표는 같은 값(40, 40, 40)이 여럿 나오는 게 자연스럽고, 이미 어림값으로 알린다. (2026-11-23 리뷰)"""
    from types import SimpleNamespace
    from app.services.pipeline import _check_figure
    rows = [["항목", "값"], ["가", "40"], ["나", "40"], ["다", "40"]]
    f = SimpleNamespace(inner_text=["0", "20", "40", "60"], caption="", kind="vector")
    p = SimpleNamespace(text="0 20 40 60")
    ctx = {"prev": "", "next": ""}
    said = {"summary": "", "detail": "", "data": rows}
    estimated = _check_figure({**said, "data_source": "estimate"}, f, p, ctx)
    labeled = _check_figure({**said, "data_source": "label"}, f, p, ctx)
    assert not any("많이 들어 있는 숫자" in c for c in estimated["checks"])
    assert any("많이 들어 있는 숫자" in c for c in labeled["checks"]) and labeled["data_source"] == "estimate"


def test_empty_row_header_is_read_as_blank_in_sentences():
    """첫 칸이 빈 행의 한 줄 문장은 화면의 행 머리글처럼 '(빈칸)'으로 시작한다 ('표 전체 듣기'에서 콜론만 들리지 않게)."""
    info = summarize([["분반", "평균", "최고"], ["1분반", "71.5", "95"], ["2분반", "68.2", "90"], ["", "70.0", "92"]])
    assert info["row_header"] and info["sentences"][2] == "(빈칸): 평균 70.0, 최고 92"

