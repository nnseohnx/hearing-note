import { useState } from "react";
import { Link } from "react-router-dom";
import { errorMessage } from "../api/client";
import { fetchResultHtml } from "../api/hearingNote";
import { useAnnounce } from "../hooks/settingsContext";
import { paths } from "../routes/paths";
import { saveBlob } from "../utils/download";

/**
 * 내려받을 파일 이름. 강의 제목을 넣어 여러 개를 받아도 구분되게 한다.
 * 파일 이름에 쓸 수 없는 글자(\ / : * ? " < > |)와 제어 문자는 밑줄로 바꾸고, 너무 길면 자른다.
 */
function resultFileName(lecture: string): string {
  const safe = lecture
    // eslint-disable-next-line no-control-regex -- 파일 이름에 못 쓰는 제어 문자를 일부러 찾는다
    .replace(/[\\/:*?"<>|\u0000-\u001f]/g, "_")
    .replace(/\s+/g, " ")
    .trim()
    .slice(0, 60)
    .trim();
  return safe ? `들리는강의노트_${safe}.html` : "들리는강의노트_결과.html";
}

/**
 * 결과 화면 위쪽의 "내려받기"와 "다른 파일 변환하기".
 * 내려받기 요청에 로그인 토큰이 필요할 수 있어서, 일반 링크 대신 axios로 파일을 받은 뒤 저장한다.
 */
export function ResultActions({ job, lecture }: { job: string; lecture: string }) {
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");
  const announce = useAnnounce();

  // 눈에 보이는 안내를 바꾸면서, 같은 문장을 알림 영역 하나로 스크린리더에게도 알린다
  function tell(message: string) {
    setStatus(message);
    announce(message);
  }

  async function handleDownload() {
    if (busy) return; // 받는 중에 또 누른 것은 무시한다
    setBusy(true);
    setError("");
    tell("파일을 준비하고 있습니다.");
    try {
      const blob = await fetchResultHtml(job);
      saveBlob(blob, resultFileName(lecture));
      tell("내려받기를 시작했습니다.");
    } catch (caught) {
      setStatus("");
      setError(errorMessage(caught));
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <p className="actions">
        {/* disabled 대신 aria-disabled를 써서, 받는 동안에도 초점이 단추에 그대로 남게 한다 */}
        <button
          type="button"
          className="primary"
          aria-disabled={busy || undefined}
          onClick={handleDownload}
        >
          결과를 HTML 파일로 내려받기
        </button>
        <Link to={paths.upload}>다른 파일 변환하기</Link>
      </p>
      <p className="status">{status}</p>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
    </>
  );
}
