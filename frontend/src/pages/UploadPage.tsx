import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { errorMessage } from "../api/client";
import { convertPdf, fetchProvider } from "../api/hearingNote";
import { PageHeading } from "../components/PageHeading";
import { useConvertResult } from "../hooks/resultContext";
import { useAnnounce } from "../hooks/settingsContext";
import { paths } from "../routes/paths";
import type { ConvertResult } from "../types/api";

const MAX_UPLOAD_BYTES = 250 * 1024 * 1024;
const BUSY_MESSAGE =
  "처리 중입니다. 그래프가 많으면 1~2분 걸릴 수 있습니다. 끝나면 결과 화면으로 이동합니다.";

/**
 * 변환이 끝났을 때 알려 줄 문장. 예: "변환이 끝났습니다. 표 1개, 그림 3개, 수식 2개를 찾았습니다."
 * 오류가 나서 처리하지 못한 쪽이 있으면 빠뜨리지 않고 함께 알린다.
 */
function doneMessage(result: ConvertResult): string {
  const { n_tables: tables, n_figures: figures, n_formulas: formulas } = result;
  const errorPages = result.pages.filter((page) =>
    (page.notices ?? []).some((notice) => notice.level === "error"),
  ).length;
  const failed = errorPages > 0 ? ` 처리하지 못한 곳이 ${errorPages}쪽 있습니다.` : "";
  const decorations = result.n_decorations
    ? ` 장식으로 본 그림 ${result.n_decorations}개는 각 쪽 끝에 적었습니다.`
    : "";
  if (tables + figures + formulas === 0) {
    return `변환이 끝났습니다. 표, 그래프, 수식을 찾지 못했습니다.${decorations}${failed}`;
  }
  return `변환이 끝났습니다. 표 ${tables}개, 그림 ${figures}개, 수식 ${formulas}개를 찾았습니다.${decorations}${failed}`;
}

/** 첫 화면: PDF를 올리고 변환을 시작한다 */
export function UploadPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const { setResult } = useConvertResult();
  // 결과 화면에서 보여 줄 결과가 없어 이리로 왔는지. 한 번 읽고 주소의 표시는 지운다 (뒤로 가기로 다시 와도 또 뜨지 않게)
  const [noResult] = useState(
    () => (location.state as { noResult?: boolean } | null)?.noResult === true,
  );
  const announce = useAnnounce();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  // 지금 쓰는 그래프 설명 방식. null은 아직 모름, ""은 확인 실패
  const [provider, setProvider] = useState<string | null>(null);

  useEffect(() => {
    if (noResult) navigate(".", { replace: true, state: null });
  }, [noResult, navigate]);

  useEffect(() => {
    let alive = true; // 화면을 떠난 뒤에 도착한 응답은 버리기 위한 표시
    fetchProvider()
      .then((data) => {
        if (alive) setProvider(data.provider);
      })
      .catch(() => {
        if (alive) setProvider("");
      });
    return () => {
      alive = false;
    };
  }, []);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return; // 처리 중에 또 누른 것은 무시한다 (같은 파일을 두 번 올리지 않게)

    // 폼 안의 입력(lecture, pdf)을 이름 그대로 담는다
    const form = new FormData(event.currentTarget);
    const pdf = form.get("pdf");
    if (!(pdf instanceof File) || !pdf.name.toLowerCase().endsWith(".pdf")) {
      setError("PDF 파일을 선택해 주세요.");
      return;
    }
    // 너무 큰 파일은 올리기 전에 알려 준다 (서버 한도는 250MB. 한참 올린 뒤에 실패하지 않게)
    if (pdf.size >= MAX_UPLOAD_BYTES) {
      setError("파일이 너무 큽니다. 250MB보다 작은 PDF를 올려 주세요.");
      return;
    }

    setBusy(true);
    setError("");
    announce(BUSY_MESSAGE);
    try {
      const response = await convertPdf(form);
      setResult(response);
      // 결과 화면으로 가면 초점이 결과 제목(h1)으로 옮겨지고, 끝났다는 사실과 개수는 알림 영역으로 알린다
      announce(doneMessage(response.result));
      navigate(paths.result);
    } catch (caught) {
      setError(errorMessage(caught));
      setBusy(false);
    }
  }

  return (
    <>
      <PageHeading title="들리는 강의노트">강의자료 속 표와 그래프를 말로 바꿔 드립니다</PageHeading>
      {noResult && (
        // 화면과 함께 처음부터 보이는 글이라 role="alert"를 쓰지 않는다 (제목 읽기를 끊지 않게). 제목 바로 뒤에 둬서 이어서 읽힌다
        <p className="warn">
          <strong>보여 줄 변환 결과가 없습니다.</strong> 결과는 변환한 브라우저 탭에만 보관되며, 탭을 닫거나
          새 탭에서 열면 사라집니다. PDF를 다시 올려 주세요.
        </p>
      )}
      <p className="lead">
        PDF 강의자료를 올리면 표와 그래프를 찾아, 스크린리더로 듣기 좋은 문장과 표로 정리해
        드립니다.
      </p>

      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}

      <form id="upload" onSubmit={handleSubmit}>
        <div className="field">
          <label htmlFor="lecture">강의 제목 (선택)</label>
          <input
            id="lecture"
            name="lecture"
            type="text"
            autoComplete="off"
            aria-describedby="lecture-help"
            placeholder="예: 자료구조 5주차 정렬"
          />
          <p id="lecture-help" className="help">
            강의 제목을 알려 주면 그래프 설명이 강의 내용에 더 맞춰집니다. 비워 두면 파일 이름을
            제목으로 씁니다.
          </p>
        </div>
        <div className="field">
          <label htmlFor="pdf">PDF 파일 (필수)</label>
          <input
            id="pdf"
            name="pdf"
            type="file"
            accept=".pdf,application/pdf"
            required
            aria-describedby="pdf-help"
          />
          <p id="pdf-help" className="help">
            글자를 선택할 수 있는 PDF만 지원합니다. 스캔한 PDF는 아직 지원하지 않습니다.
          </p>
        </div>
        {/* disabled 대신 aria-disabled를 써서, 처리 중에도 초점이 단추에 그대로 남게 한다 */}
        <button type="submit" id="submit" className="primary" aria-disabled={busy || undefined}>
          {busy ? "처리 중…" : "표·그래프 설명 만들기"}
        </button>
        {/* 눈으로 보는 안내. 스크린리더에게는 위의 announce()가 알림 영역 하나로 알린다 */}
        <p id="status" className="status">
          {busy ? BUSY_MESSAGE : ""}
        </p>
      </form>

      <section aria-labelledby="how">
        <h2 id="how">결과 화면 사용법</h2>
        <ul>
          <li>
            <strong>제목으로 이동:</strong> NVDA·센스리더는 <kbd>H</kbd>, VoiceOver(Mac)는{" "}
            <kbd>VO</kbd>+<kbd>Command</kbd>+<kbd>H</kbd>, iPhone VoiceOver는 로터에서 '제목'을 고른 뒤
            위아래로 쓸어 넘기세요. 쪽은 제목2, 표와 그림은 제목3입니다.
          </li>
          <li>
            <strong>표로 이동:</strong> NVDA·센스리더는 <kbd>T</kbd>. 표 안에서는 <kbd>Ctrl</kbd>+
            <kbd>Alt</kbd>+방향키로 칸을 이동하면 머리글을 함께 읽어 줍니다.
          </li>
          <li>
            <strong>자세히 듣기:</strong> '자세한 설명' 단추에서 <kbd>Enter</kbd> 또는{" "}
            <kbd>Space</kbd>를 누르면 펼쳐집니다.
          </li>
          <li>
            <strong>저시력 사용자:</strong> 위쪽 '고대비'와 '가+' 단추로 화면을 바꿀 수 있고, 설정은
            다음에도 유지됩니다.
          </li>
        </ul>
      </section>
      <p>
        <Link to={paths.dataset}>AI Hub 차트 데이터로 시범 보기</Link>
      </p>
      {provider !== null && (
        <p className="help">
          {provider === ""
            ? "현재 그래프 설명 방식을 확인하지 못했습니다."
            : `현재 그래프 설명 방식: ${provider}`}
        </p>
      )}
    </>
  );
}
