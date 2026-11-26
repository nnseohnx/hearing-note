import { useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";
import { errorMessage } from "../api/client";
import { describeDataset } from "../api/hearingNote";
import { useAnnounce } from "../hooks/settingsContext";
import type { DatasetDescribe } from "../types/api";
import { DataTable } from "./DataTable";
import { GraphSound } from "./GraphSound";
import { ScoreList } from "./ScoreList";

interface AiSectionProps {
  id: string;
  /** 지금 쓰는 그래프 설명 방식 이름 */
  provider: string;
}

const BUSY_MESSAGE = "처리 중입니다. 1~2분 걸릴 수 있습니다. 끝나면 이 아래에 AI 설명이 나타납니다.";

/** "AI 설명 만들기" 단추와, 만들어진 AI 설명·정답 비교 */
export function AiSection({ id, provider }: AiSectionProps) {
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<DatasetDescribe | null>(null);
  const [error, setError] = useState("");
  const aiHeading = useRef<HTMLHeadingElement>(null);
  const announce = useAnnounce();

  const ai = result?.ai ?? null;

  // AI 설명이 화면에 나오면 그 제목으로 초점을 옮겨 스크린리더가 바로 읽기 시작하게 한다
  useEffect(() => {
    if (ai) aiHeading.current?.focus();
  }, [ai]);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return; // 처리 중에 또 누른 것은 무시한다
    setBusy(true);
    setError("");
    announce(BUSY_MESSAGE);
    try {
      const response = await describeDataset(id);
      // 끝나면 알림 영역의 "처리 중입니다"를 지운다. 성공하면 AI 설명 제목으로 초점이 옮겨져 읽히고,
      // 실패하면 role="alert" 문단이 읽어 준다 (그대로 두면 끝난 뒤에도 처리 중이라고 들린다)
      announce("");
      setResult(response);
      if (!response.ai) {
        // AI 키가 없으면 서버가 안내 문장(error)을 보내 준다
        setError(response.error || "AI 설명을 받지 못했습니다.");
      }
    } catch (caught) {
      announce("");
      setError(errorMessage(caught));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section aria-labelledby="aih">
      <h2 id="aih">AI 설명 (그림만 보고 생성)</h2>

      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}

      {!ai && (
        <form onSubmit={handleSubmit}>
          <p className="help">
            AI가 이 차트 그림만 보고 설명을 만들고, 정답과 비교합니다. 사용 중인 방식: {provider}
          </p>
          {/* disabled 대신 aria-disabled를 써서, 처리 중에도 초점이 단추에 그대로 남게 한다 */}
          <button type="submit" className="primary" id="submit" aria-disabled={busy || undefined}>
            {busy ? "처리 중…" : "AI 설명 만들기"}
          </button>
          {/* 눈으로 보는 안내. 스크린리더에게는 announce()가 알림 영역 하나로 알린다 */}
          <p id="status" className="status">
            {busy ? BUSY_MESSAGE : ""}
          </p>
        </form>
      )}

      {ai && (
        <>
          <article className="item" aria-labelledby="ai-h">
            <h3 id="ai-h" tabIndex={-1} ref={aiHeading}>
              AI 요약: {ai.summary}
            </h3>
            {ai.note && <p className="note">{ai.note}</p>}
            {/* 요약(제목)을 먼저 듣고, 자세한 설명은 원할 때 펼쳐서 듣는다 */}
            <details className="detail-box">
              <summary>AI 상세 설명 보기</summary>
              <p className="say">{ai.detail}</p>
            </details>
            {ai.data.length > 1 && (
              <>
                <DataTable
                  caption="AI가 그래프에서 읽은 값"
                  regionLabel="AI가 읽은 값 표"
                  rows={ai.data}
                  rowHeader
                />
                <GraphSound rows={ai.data} label="AI가 읽은 그래프" />
              </>
            )}
          </article>
          {result?.score && <ScoreList score={result.score} />}
        </>
      )}
    </section>
  );
}
