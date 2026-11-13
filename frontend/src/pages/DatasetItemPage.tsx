import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { errorMessage } from "../api/client";
import { fetchDatasetDetail } from "../api/hearingNote";
import { AiSection } from "../components/AiSection";
import { AnswerSection } from "../components/AnswerSection";
import { DatasetImage } from "../components/DatasetImage";
import { PageHeading } from "../components/PageHeading";
import { paths } from "../routes/paths";
import type { DatasetDetail } from "../types/api";

/** 차트 하나의 화면: 정답 설명과 값 표를 보고, AI 설명을 만들어 비교한다 */
export function DatasetItemPage({ id }: { id: string }) {
  const [detail, setDetail] = useState<DatasetDetail | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let alive = true; // 화면을 떠난 뒤에 도착한 응답은 버리기 위한 표시
    fetchDatasetDetail(id)
      .then((data) => {
        if (alive) setDetail(data);
      })
      .catch((caught: unknown) => {
        if (alive) setError(errorMessage(caught));
      });
    return () => {
      alive = false;
    };
  }, [id]);

  // 아직 받는 중이거나 실패했을 때: 제목(h1)은 항상 하나 있어야 하므로 안내 제목을 보여 준다
  if (!detail) {
    return (
      <>
        <p>
          <Link to={paths.dataset}>차트 목록으로</Link>
        </p>
        <PageHeading key="waiting" title="차트 데이터 시범 - 들리는 강의노트">
          차트 데이터 시범
        </PageHeading>
        <p className="status" role="status" aria-live="polite">
          {error ? "" : "차트를 불러오는 중입니다."}
        </p>
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
      </>
    );
  }

  const { item, nav, provider } = detail;

  return (
    <>
      <p>
        <Link to={paths.dataset}>차트 목록으로</Link>
        {nav.prev && (
          <>
            {" · "}
            <Link to={paths.datasetItem(nav.prev)}>이전 차트</Link>
          </>
        )}
        {nav.next && (
          <>
            {" · "}
            <Link to={paths.datasetItem(nav.next)}>다음 차트</Link>
          </>
        )}
      </p>

      {/* key를 달리해서, 차트 내용이 도착하면 제목을 새로 그리고 초점도 새 제목으로 옮긴다 */}
      <PageHeading key="loaded" title={`${item.title} - 차트 데이터 시범`}>
        {item.title}
      </PageHeading>
      <p className="lead">
        {item.kind} · 분야: {item.category} · 데이터 번호 {item.id}
      </p>

      <DatasetImage
        id={item.id}
        alt={`${item.title} ${item.kind} 원본. 내용은 아래 설명과 값 표에 있습니다.`}
      />
      <AnswerSection item={item} />
      <AiSection id={item.id} provider={provider} />
    </>
  );
}
