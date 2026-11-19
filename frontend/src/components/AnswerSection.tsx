import type { DatasetItem } from "../types/api";
import { DataTable } from "./DataTable";
import { GraphSound } from "./GraphSound";

/** 사람이 쓴 정답 설명: 한 줄 요약, 자세한 설명, 그래프 값 표 */
export function AnswerSection({ item }: { item: DatasetItem }) {
  return (
    <section aria-labelledby="ans">
      <h2 id="ans">정답 설명 (사람이 작성)</h2>
      <article className="item">
        <h3>한 줄 요약</h3>
        <ul>
          {item.summary.map((sentence, index) => (
            <li key={index}>{sentence}</li>
          ))}
        </ul>
        <h3>자세한 설명</h3>
        <p className="say">{item.description}</p>
        {item.table.length > 0 && (
          <>
            <h3>그래프 값 표</h3>
            <DataTable
              caption={`${item.title}: 그래프 값 (${item.table.length - 1}개 항목)`}
              regionLabel="그래프 값 표, 가로로 스크롤 가능"
              rows={item.table}
              rowHeader
            />
            <GraphSound rows={item.table} label="정답 그래프" />
          </>
        )}
      </article>
    </section>
  );
}
