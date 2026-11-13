import type { Rows } from "../types/api";

interface DataTableProps {
  /** 표 제목. 스크린리더가 표에 들어갈 때 먼저 읽어 준다 */
  caption: string;
  /** 표를 감싼 스크롤 영역의 이름 */
  regionLabel: string;
  /** 첫 행은 머리글, 나머지는 내용 */
  rows: Rows;
  /** true이면 각 행의 첫 칸을 행 머리글(th scope="row")로 만든다 */
  rowHeader: boolean;
  /** 열 머리글이 비어 있을 때 대신 보여 줄 글자 */
  emptyHeaderText?: string;
}

/**
 * 자료를 담은 표. 칸을 옮길 때 스크린리더가 머리글을 함께 읽도록
 * caption과 th scope="col"/"row"를 꼭 넣는다. (모양을 잡는 용도로는 쓰지 않는다)
 */
export function DataTable({ caption, regionLabel, rows, rowHeader, emptyHeaderText }: DataTableProps) {
  const head = rows[0] ?? [];
  const body = rows.slice(1);

  return (
    // 표가 화면보다 넓으면 가로로 스크롤된다. 키보드로도 스크롤할 수 있게 초점을 받을 수 있어야 한다.
    <div className="table-wrap" tabIndex={0} role="region" aria-label={regionLabel}>
      <table>
        <caption>{caption}</caption>
        <thead>
          <tr>
            {head.map((cell, index) => (
              <th key={index} scope="col">
                {cell || emptyHeaderText}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {body.map((row, rowIndex) => (
            <tr key={rowIndex}>
              {row.map((cell, index) =>
                index === 0 && rowHeader ? (
                  <th key={index} scope="row">
                    {cell}
                  </th>
                ) : (
                  <td key={index}>{cell}</td>
                ),
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
