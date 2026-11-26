import { useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { errorMessage, isCanceled } from "../api/client";
import { convertPdf, fetchProvider } from "../api/hearingNote";
import { PageHeading } from "../components/PageHeading";
import { useConvertResult } from "../hooks/resultContext";
import { useAnnounce } from "../hooks/settingsContext";
import { paths } from "../routes/paths";
import type { ConvertResult } from "../types/api";
import { pdfFileError } from "../utils/upload";

// 걸리는 시간은 실제로 잰 값으로 말한다. (예전 "1~2분"은 44쪽 수치해석 5분, 75쪽 곤충생태학 6분과 맞지 않았다)
const BUSY_MESSAGE =
  "처리 중입니다. 몇 쪽짜리 자료는 1분 안팎, 그림이 100개쯤인 자료는 6분쯤 걸립니다. 끝나면 결과 화면으로 이동합니다.";
// 오래 걸릴 때 스크린리더 사용자도 아직 처리 중인지 알 수 있게, 이만큼(초)마다 지난 시간을 조용히 알린다
const PROGRESS_ANNOUNCE_SECONDS = 60;
// 설명 방식 확인: 서버가 막 켜지는 중이면 처음 몇 번은 실패할 수 있어서, 2초·4초 간격으로 모두 3번까지 묻는다
const PROVIDER_TRIES = 3;
const PROVIDER_RETRY_MS = 2000;

/** 지난 시간을 "1분 5초"처럼 말한다. 딱 맞는 분은 "1분"으로 ("1분 0초"는 어색하게 들린다) */
function elapsedText(seconds: number): string {
  const minutes = Math.floor(seconds / 60);
  const rest = seconds % 60;
  if (minutes === 0) return `${rest}초`;
  return rest === 0 ? `${minutes}분` : `${minutes}분 ${rest}초`;
}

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
  const limited = result.ai_time_limit
    ? ` 변환 시간 한도를 넘어 ${result.ai_time_limit.pages.length}쪽의 일부 그림·수식은 AI 설명 없이 처리했습니다.`
    : "";
  const decorations = result.n_decorations
    ? ` 장식으로 본 그림 ${result.n_decorations}개는 각 쪽 끝에 적었습니다.`
    : "";
  if (tables + figures + formulas === 0) {
    return `변환이 끝났습니다. 표, 그래프, 수식을 찾지 못했습니다.${decorations}${failed}${limited}`;
  }
  return `변환이 끝났습니다. 표 ${tables}개, 그림 ${figures}개, 수식 ${formulas}개를 찾았습니다.${decorations}${failed}${limited}`;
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
  // 서버·연결 오류처럼 폼 전체에 대한 오류. 파일 칸 오류는 fileError 에 따로 두고 칸 바로 아래에 보여 준다
  const [error, setError] = useState("");
  const [fileError, setFileError] = useState("");
  const fileInput = useRef<HTMLInputElement>(null);
  // 지금 쓰는 그래프 설명 방식. null은 아직 모름(묻는 중), ""은 확인 실패
  const [provider, setProvider] = useState<string | null>(null);
  // "다시 확인하기"를 누를 때마다 1씩 늘려 설명 방식을 다시 묻는다
  const [providerCheck, setProviderCheck] = useState(0);
  // 변환을 기다린 시간(초). 눈으로 보는 안내에만 쓰고, 스크린리더에게 매초 알리지는 않는다 (말이 끊기지 않게)
  const [elapsed, setElapsed] = useState(0);
  const abort = useRef<AbortController | null>(null);
  const submitButton = useRef<HTMLButtonElement>(null);
  // "다시 확인하기"를 눌렀는지. 누르면 단추가 사라지므로, 초점을 안내 문장으로 옮겨 제자리를 잃지 않게 한다
  const [retried, setRetried] = useState(false);
  const providerNote = useRef<HTMLParagraphElement>(null);
  // 다시 확인한 결과를 알릴지. 초점이 가 있는 안내 문장이 조용히 바뀌면 스크린리더 사용자는 결과를 모른다
  const tellProvider = useRef(false);
  // 화면을 떠났는지. 떠나면서 멈춘 요청에는 '취소했습니다'를 알리지 않는다 (사용자가 누른 취소가 아니므로)
  const left = useRef(false);

  useEffect(() => {
    if (noResult) navigate(".", { replace: true, state: null });
  }, [noResult, navigate]);

  useEffect(() => {
    let alive = true; // 화면을 떠난 뒤에 도착한 응답은 버리기 위한 표시
    let timer: number | undefined;
    function ask(attempt: number) {
      fetchProvider()
        .then((data) => {
          if (!alive) return;
          setProvider(data.provider);
          if (tellProvider.current) announce(`현재 그래프 설명 방식: ${data.provider}`);
          tellProvider.current = false;
        })
        .catch(() => {
          if (!alive) return;
          if (attempt < PROVIDER_TRIES) {
            timer = window.setTimeout(() => ask(attempt + 1), PROVIDER_RETRY_MS * attempt);
          } else {
            setProvider("");
            if (tellProvider.current) {
              announce("그래프 설명 방식을 이번에도 확인하지 못했습니다. 잠시 뒤 다시 확인해 주세요.");
            }
            tellProvider.current = false;
          }
        });
    }
    ask(1);
    return () => {
      alive = false;
      window.clearTimeout(timer);
    };
  }, [providerCheck, announce]);

  // 처리 중에는 1초마다 지난 시간을 늘린다
  useEffect(() => {
    if (!busy) return;
    setElapsed(0);
    const timer = window.setInterval(() => setElapsed((seconds) => seconds + 1), 1000);
    return () => window.clearInterval(timer);
  }, [busy]);

  // 지난 시간은 눈으로만 보였다. 1분마다 알림 영역으로도 알린다 (몇 분 동안 아무 소리가 없으면 멈춘 것인지 알 수 없다)
  useEffect(() => {
    if (busy && elapsed > 0 && elapsed % PROGRESS_ANNOUNCE_SECONDS === 0) {
      announce(`아직 처리 중입니다. ${elapsedText(elapsed)} 지났습니다.`);
    }
  }, [busy, elapsed, announce]);

  // 화면을 떠나면 기다리던 요청도 멈춘다.
  // 개발 서버(StrictMode)는 effect를 켜기→정리→다시 켜기로 두 번 돌린다. 켤 때 false로 되돌리지 않으면
  // 화면을 떠나지 않았는데도 '떠났음'으로 남아, 사용자가 누른 취소를 알리지 못하고 초점을 잃는다
  useEffect(() => {
    left.current = false;
    return () => {
      left.current = true;
      abort.current?.abort();
    };
  }, []);

  function retryProvider() {
    setProvider(null);
    setRetried(true);
    tellProvider.current = true;
    setProviderCheck((count) => count + 1);
    // 단추가 '확인하는 중' 문장으로 바뀐 뒤에 초점을 옮긴다
    window.setTimeout(() => providerNote.current?.focus(), 0);
  }

  function cancelConvert() {
    abort.current?.abort();
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return; // 처리 중에 또 누른 것은 무시한다 (같은 파일을 두 번 올리지 않게)

    // 폼 안의 입력(lecture, pdf)을 이름 그대로 담는다
    const form = new FormData(event.currentTarget);
    // 파일이 없거나, PDF가 아니거나, 너무 크면 올리기 전에 알린다.
    // 이유를 파일 칸 바로 아래에 적고(aria-describedby) 초점을 고칠 곳인 파일 칸으로 옮긴다.
    // 초점이 옮겨지면 스크린리더가 칸 이름과 함께 오류 문장을 읽으므로 role="alert"는 쓰지 않는다 (두 번 읽지 않게)
    const problem = pdfFileError(form.get("pdf"));
    setError("");
    setFileError(problem);
    if (problem) {
      fileInput.current?.focus();
      return;
    }

    setBusy(true);
    announce(BUSY_MESSAGE);
    const controller = new AbortController();
    abort.current = controller;
    try {
      const response = await convertPdf(form, controller.signal);
      setResult(response);
      // 결과 화면으로 가면 초점이 결과 제목(h1)으로 옮겨지고, 끝났다는 사실과 개수는 알림 영역으로 알린다
      announce(doneMessage(response.result));
      navigate(paths.result);
    } catch (caught) {
      setBusy(false);
      if (isCanceled(caught)) {
        if (left.current) return; // 다른 화면으로 가면서 멈춘 것: 알릴 것이 없다
        // 취소 단추가 사라지므로 초점을 변환 단추로 옮겨, 초점이 화면 맨 처음으로 튀지 않게 한다
        submitButton.current?.focus();
        announce("변환을 취소했습니다. 같은 파일이나 다른 파일로 다시 시작할 수 있습니다.");
        return;
      }
      // 오류는 role="alert" 문단이 읽어 준다. 알림 영역에 남은 "처리 중입니다"는 지운다
      // (그대로 두면 스크린리더로 화면을 훑을 때 실패한 뒤에도 처리 중이라고 들린다)
      announce("");
      setError(errorMessage(caught));
    } finally {
      abort.current = null;
    }
  }

  return (
    <>
      {/* 첫 제목만 듣고도 어떤 서비스인지 알 수 있게 서비스 이름을 넣는다 */}
      <PageHeading title="들리는 강의노트">들리는 강의노트: PDF 올리기</PageHeading>
      {noResult && (
        // 화면과 함께 처음부터 보이는 글이라 role="alert"를 쓰지 않는다 (제목 읽기를 끊지 않게). 제목 바로 뒤에 둬서 이어서 읽힌다
        <p className="warn">
          <strong>보여 줄 변환 결과가 없습니다.</strong> 결과는 변환한 브라우저 탭에만 보관되며, 탭을 닫거나
          새 탭에서 열면 사라집니다. PDF를 다시 올려 주세요.
        </p>
      )}
      <p className="lead">
        강의자료 속 표와 그래프를 말로 바꿔 드립니다. PDF 강의자료를 올리면 표와 그래프를 찾아,
        스크린리더로 듣기 좋은 문장과 표로 정리합니다.
      </p>

      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}

      {/* 이름이 있어야 랜드마크로 다닐 때 "PDF 올리기 서식"처럼 무슨 영역인지 들린다.
          noValidate: 브라우저 기본 검사 대신 아래 handleSubmit 이 같은 말투로 알린다 */}
      <form id="upload" aria-label="PDF 올리기" noValidate onSubmit={handleSubmit}>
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
            ref={fileInput}
            // required 를 쓰면 아무것도 하기 전부터 "입력 오류"로 읽힌다. 필수라는 것만 알리고, 오류는 제출해 본 뒤에만 표시한다
            aria-required="true"
            aria-invalid={fileError ? true : undefined}
            aria-describedby={fileError ? "pdf-error pdf-help" : "pdf-help"}
            // 다른 파일을 고르면 지난 오류는 지운다 (고친 뒤에도 오류로 읽히지 않게)
            onChange={() => setFileError("")}
          />
          {fileError && (
            <p id="pdf-error" className="error">
              {fileError}
            </p>
          )}
          <p id="pdf-help" className="help">
            글자를 선택할 수 있는 PDF만 지원합니다. 스캔한 PDF는 아직 지원하지 않습니다.
          </p>
        </div>
        {/* disabled 대신 aria-disabled를 써서, 처리 중에도 초점이 단추에 그대로 남게 한다 */}
        <p className="actions">
          <button
            ref={submitButton}
            type="submit"
            id="submit"
            className="primary"
            aria-disabled={busy || undefined}
          >
            {busy ? "처리 중…" : "표·그래프 설명 만들기"}
          </button>
          {busy && (
            <button type="button" onClick={cancelConvert}>
              변환 취소
            </button>
          )}
        </p>
        {/* 눈으로 보는 안내. 스크린리더에게는 위의 announce()가 알림 영역 하나로 알린다 */}
        <p id="status" className="status">
          {busy ? `${BUSY_MESSAGE} (지난 시간: ${elapsedText(elapsed)})` : ""}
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
            <strong>수식 구조 탐색:</strong> 수식마다 'MathML' 단추를 펼치면 분수·첨자를 한 부분씩 탐색할 수
            있습니다. 다만 스크린리더가 영어로 읽습니다(NVDA는 2026.1부터 따로 설치하지 않아도 되지만 한국어 규칙이
            없음). 한국어로는 수식마다 있는 한국어 읽기 문장을 들어 주세요.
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
      {(provider !== null || retried) && (
        <p className="help" ref={providerNote} tabIndex={-1}>
          {provider === null && "그래프 설명 방식을 다시 확인하는 중입니다…"}
          {provider === "" && (
            <>
              현재 그래프 설명 방식을 확인하지 못했습니다. 서버가 켜지는 중일 수 있습니다.{" "}
              <button type="button" onClick={retryProvider}>
                다시 확인하기
              </button>
            </>
          )}
          {provider && `현재 그래프 설명 방식: ${provider}`}
        </p>
      )}
    </>
  );
}
