import type { ResultTable } from "../types/api";
import { DataTable } from "./DataTable";
import { SpeakButton } from "./SpeakButton";

/** 결과 화면의 표 하나: 요약을 먼저, 원본 표, 그리고 한 줄씩 듣기는 접어 둔다 */
export function TableItem({ table }: { table: ResultTable }) {
  const headingId = `t${table.no}`;
  const rowCount = Math.max(table.rows.length - 1, 0);
  const columnCount = table.rows[0]?.length ?? 0;

  return (
    <article className="item" aria-labelledby={headingId}>
      <h3 id={headingId} tabIndex={-1}>
        표 {table.no}: {table.title}
      </h3>
      <p className="say">{table.summary}</p>
      <SpeakButton text={table.summary} />
      <DataTable
        caption={`표 ${table.no}: ${table.title} (${rowCount}행 ${columnCount}열)`}
        regionLabel={`표 ${table.no} 원본, 가로로 스크롤 가능`}
        rows={table.rows}
        rowHeader={table.row_header}
        emptyHeaderText="(빈칸)"
      />
      <details>
        <summary>표 {table.no} 내용을 한 줄씩 문장으로 듣기</summary>
        <ul>
          {table.sentences.map((sentence, index) => (
            <li key={index}>{sentence}</li>
          ))}
        </ul>
      </details>
    </article>
  );
}
