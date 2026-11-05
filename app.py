"""들리는 강의노트 - 웹 서버  [담당: 남서현]

실행:  python app.py   →  브라우저에서 http://127.0.0.1:5000
"""
import os, uuid, pathlib
from flask import Flask, render_template, request, send_file, abort, redirect, url_for
from dotenv import load_dotenv

load_dotenv()
from hearing_note.pipeline import run                      # noqa: E402
from hearing_note.figure_describe import provider_name     # noqa: E402

BASE = pathlib.Path(__file__).parent
OUT = BASE / "output"
UPLOAD = BASE / "uploads"
OUT.mkdir(exist_ok=True)
UPLOAD.mkdir(exist_ok=True)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024  # 50MB


def _inline_assets():
    """다운로드용 HTML은 파일 하나로 열려야 하므로 CSS·JS를 안에 넣는다."""
    css = (BASE / "static" / "style.css").read_text(encoding="utf-8")
    js = (BASE / "static" / "app.js").read_text(encoding="utf-8")
    return css, js


@app.get("/")
def index():
    return render_template("index.html", provider=provider_name(), error=request.args.get("error"))


@app.post("/convert")
def convert():
    f = request.files.get("pdf")
    lecture = (request.form.get("lecture") or "").strip() or "강의자료"
    if not f or not f.filename.lower().endswith(".pdf"):
        return redirect(url_for("index", error="PDF 파일을 선택해 주세요."))
    job = uuid.uuid4().hex[:10]
    pdf_path = UPLOAD / f"{job}.pdf"
    f.save(pdf_path)
    try:
        result = run(str(pdf_path), lecture)
    except Exception as e:
        return redirect(url_for("index", error=f"PDF를 읽지 못했습니다. ({type(e).__name__})"))
    finally:
        pdf_path.unlink(missing_ok=True)  # 저작권 보호: 원본은 바로 삭제

    css, js = _inline_assets()
    standalone = render_template("result.html", r=result, job=job, standalone=True,
                                 inline_css=css, inline_js=js, provider=provider_name())
    (OUT / f"{job}.html").write_text(standalone, encoding="utf-8")
    return render_template("result.html", r=result, job=job, standalone=False, provider=provider_name())


@app.get("/download/<job>")
def download(job):
    if not job.isalnum():
        abort(404)
    path = OUT / f"{job}.html"
    if not path.exists():
        abort(404)
    return send_file(path, as_attachment=True, download_name="들리는강의노트_결과.html")


# ---------------- AI Hub 차트 데이터 시범 ----------------
from hearing_note import aihub                                   # noqa: E402
from hearing_note.figure_describe import describe, _provider    # noqa: E402


@app.get("/dataset")
def dataset():
    items = aihub.load()
    groups = {}
    for it in items:
        groups.setdefault(it["kind"], []).append(it)
    return render_template("dataset.html", groups=groups, total=len(items), provider=provider_name())


@app.get("/dataset/image/<cid>")
def dataset_image(cid):
    it = aihub.get(cid)
    if not it:
        abort(404)
    return send_file(it["img"])


@app.route("/dataset/<cid>", methods=["GET", "POST"])
def dataset_item(cid):
    it = aihub.get(cid)
    if not it:
        abort(404)
    ai, sc = None, None
    if request.method == "POST":
        if _provider() is None:
            ai = {"error": "AI 키가 설정되지 않아 설명을 만들 수 없습니다. README의 'AI 그래프 설명 켜기'를 참고하세요."}
        else:
            ctx = {"lecture": "(그래프만 보고 설명)", "cur": "(없음)", "prev": "(없음)", "next": "(없음)"}
            ai = describe(aihub.png_bytes(it["img"]), ctx, [], "")
            sc = aihub.score(f"{ai.get('summary', '')} {ai.get('detail', '')} {ai.get('data', '')}", it)
    items = aihub.load()
    idx = next(i for i, x in enumerate(items) if x["id"] == cid)
    nav = {"prev": items[idx - 1]["id"] if idx > 0 else None,
           "next": items[idx + 1]["id"] if idx + 1 < len(items) else None}
    return render_template("dataset_item.html", it=it, ai=ai, sc=sc, nav=nav, provider=provider_name())


if __name__ == "__main__":
    app.run(debug=True, port=int(os.getenv("PORT", 5000)))
