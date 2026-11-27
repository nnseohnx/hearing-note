import { useEffect, useRef, useState } from "react";
import type { Rows } from "../types/api";

interface DataTableProps {
  /** 표 제목. 스크린리더가 표에 들어갈 때 먼저 읽어 준다 */
  caption: string;
  /** 표를 감싼 스크롤 영역의 이름. 가로로 넘칠 때만 쓰이며 ", 가로로 스크롤 가능"이 붙는다 */
  regionLabel: string;
  /** 첫 행은 머리글, 나머지는 내용 */
  rows: Rows;
  /** true이면 각 행의 첫 칸을 행 머리글(th scope="row")로 만든다 */
  rowHeader: boolean;
  /** 열 머리글이 비어 있을 때 대신 보여 줄 글자. 없으면 첫 열은 "항목", 나머지는 "(빈칸)"
   * (빈 머리글은 스크린리더가 아무 말도 하지 않아, 칸을 옮길 때 어느 열인지 알 수 없다) */
  emptyHeaderText?: string;
}

/**
 * 자료를 담은 표. 칸을 옮길 때 스크린리더가 머리글을 함께 읽도록
 * caption과 th scope="col"/"row"를 꼭 넣는다. (모양을 잡는 용도로는 쓰지 않는다)
 */
export function DataTable({ caption, regionLabel, rows, rowHeader, emptyHeaderText }: DataTableProps) {
  const head = rows[0] ?? [];
  const body = rows.slice(1);
  const wrap = useRef<HTMLDivElement>(null);
  const [scrollable, setScrollable] = useState(false);

  // 표가 화면보다 넓어 가로로 넘칠 때만 스크롤 영역으로 알린다. 넘치지 않는데도 "가로로 스크롤 가능"이라 하고
  // Tab 멈춤을 두면, 키보드·스크린리더 사용자가 할 일 없는 곳에 한 번씩 더 멈춘다. 글자 크기·창 너비가 바뀌면 다시 잰다.
  useEffect(() => {
    const element = wrap.current;
    if (!element) return;
    const measure = () => setScrollable(element.scrollWidth > element.clientWidth + 1);
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(element);
    if (element.firstElementChild) observer.observe(element.firstElementChild);
    return () => observer.disconnect();
  }, []);

  return (
    // 넘칠 때는 키보드로도 스크롤할 수 있게 초점을 받을 수 있어야 한다.
    <div
      ref={wrap}
      className="table-wrap"
      tabIndex={scrollable ? 0 : undefined}
      role={scrollable ? "region" : undefined}
      aria-label={scrollable ? `${regionLabel}, 가로로 스크롤 가능` : undefined}
    >
      <table>
        <caption>{caption}</caption>
        <thead>
          <tr>
            {head.map((cell, index) => (
              <th key={index} scope="col">
                {cell || emptyHeaderText || (index === 0 ? "항목" : "(빈칸)")}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {body.map((row, rowIndex) => (
            <tr key={rowIndex}>
              {row.map((cell, index) =>
                index === 0 && rowHeader ? (
                  // 빈 행 머리글도 열 머리글처럼 "(빈칸)"으로 채운다 (비어 있으면 스크린리더가 그 행에서 아무 말도 하지 않는다)
                  <th key={index} scope="row">
                    {cell || "(빈칸)"}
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
