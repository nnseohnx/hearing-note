import type { ResultPage } from "../types/api";
import { shorten } from "../utils/text";

/** 목차 항목이 이보다 많으면 접어 둔다. 펼쳐 두면 Tab으로 본문까지 가는 데 링크마다 한 번씩 눌러야 한다
 * (수치해석 6장 94개, 곤충생태학 182개). 접어 두면 단추 하나만 지나면 된다. */
const TOC_OPEN_MAX = 12;

/** 결과 화면의 목차. 링크를 누르면 해당 표·그림·수식의 제목(h3)으로 이동한다. */
export function ResultToc({ pages }: { pages: ResultPage[] }) {
  // 쪽마다 표 → 그림 → 수식 순서로 한 줄씩 만든다 (본문 순서와 같게)
  const items = pages.flatMap((page) => [
    ...page.tables.map((table) => (
      <li key={`t${table.no}`}>
        <a href={`#t${table.no}`}>
          {page.number}쪽 표 {table.no}: {table.title}
        </a>
      </li>
    )),
    ...page.figures.map((figure) => (
      <li key={`f${figure.no}`}>
        <a href={`#f${figure.no}`}>
          {page.number}쪽 그림 {figure.no}: {figure.summary}
        </a>
      </li>
    )),
    ...page.formulas.map((formula) => (
      <li key={`m${formula.no}`}>
        <a href={`#m${formula.no}`}>
          {page.number}쪽 수식 {formula.no}: {formula.label || shorten(formula.reading)}
        </a>
      </li>
    )),
  ]);
  const count = (key: "tables" | "figures" | "formulas") =>
    pages.reduce((sum, page) => sum + page[key].length, 0);

  return (
    <nav aria-labelledby="toc-title" className="toc">
      <h2 id="toc-title">목차</h2>
      {items.length <= TOC_OPEN_MAX ? (
        <ol>{items}</ol>
      ) : (
        <details>
          <summary>
            목차 펼치기 ({items.length}개: 표 {count("tables")}개, 그림 {count("figures")}개, 수식{" "}
            {count("formulas")}개)
          </summary>
          <ol>{items}</ol>
        </details>
      )}
    </nav>
  );
}
