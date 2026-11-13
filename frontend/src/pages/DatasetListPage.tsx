import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { errorMessage } from "../api/client";
import { fetchDatasetList } from "../api/hearingNote";
import { PageHeading } from "../components/PageHeading";
import { paths } from "../routes/paths";
import type { DatasetList } from "../types/api";

/** 차트 데이터(시범) 목록 화면 */
export function DatasetListPage() {
  const [list, setList] = useState<DatasetList | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let alive = true; // 화면을 떠난 뒤에 도착한 응답은 버리기 위한 표시
    fetchDatasetList()
      .then((data) => {
        if (alive) setList(data);
      })
      .catch((caught: unknown) => {
        if (alive) setError(errorMessage(caught));
      });
    return () => {
      alive = false;
    };
  }, []);

  return (
    <>
      <PageHeading title="차트 데이터 시범 - 들리는 강의노트">차트 데이터 시범 (AI Hub)</PageHeading>
      {list && (
        <p className="lead">
          AI Hub 「차트 이미지-텍스트 쌍 데이터」에서 고른 차트 {list.total}개입니다. 차트를 고르면
          사람이 쓴 정답 설명과 값 표를 보고, AI 설명을 만들어 정답과 비교할 수 있습니다.
        </p>
      )}
      <p>
        <Link to={paths.upload}>PDF 변환 화면으로 가기</Link>
      </p>

      {/* 목록이 오면 조용히 알려 준다. 스크린리더 사용자가 기다리는 중인지 알 수 있게 */}
      <p className="status" role="status" aria-live="polite">
        {!list && !error ? "차트 목록을 불러오는 중입니다." : ""}
      </p>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {list && list.total === 0 && (
        <p role="alert">
          데이터를 찾지 못했습니다. 서버의 데이터 폴더에 목록.csv와 차트 폴더가 있는지 확인하세요.
        </p>
      )}

      {list?.groups.map((group, index) => (
        <section key={group.kind} aria-labelledby={`g${index + 1}`}>
          <h2 id={`g${index + 1}`}>
            {group.kind} ({group.items.length}개)
          </h2>
          <ol>
            {group.items.map((item) => (
              <li key={item.id}>
                <Link to={paths.datasetItem(item.id)}>{item.title}</Link>{" "}
                <span className="help">({item.category})</span>
              </li>
            ))}
          </ol>
        </section>
      ))}
      {list && <p className="help">그래프 설명 방식: {list.provider}</p>}
    </>
  );
}
