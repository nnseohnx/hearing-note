import type { ResultPage } from "../types/api";
import { shorten } from "../utils/text";

/** 결과 화면의 목차. 링크를 누르면 해당 표·그림·수식의 제목(h3)으로 이동한다. */
export function ResultToc({ pages }: { pages: ResultPage[] }) {
  return (
    <nav aria-labelledby="toc-title" className="toc">
      <h2 id="toc-title">목차</h2>
      <ol>
        {/* 쪽마다 표 → 그림 → 수식 순서로 한 줄씩 만든다 (본문 순서와 같게) */}
        {pages.flatMap((page) => [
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
                {page.number}쪽 수식 {formula.no}: {shorten(formula.reading)}
              </a>
            </li>
          )),
        ])}
      </ol>
    </nav>
  );
}
