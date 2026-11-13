import { Navigate } from "react-router-dom";
import { FigureItem } from "../components/FigureItem";
import { FormulaItem } from "../components/FormulaItem";
import { PageHeading } from "../components/PageHeading";
import { ResultActions } from "../components/ResultActions";
import { ResultToc } from "../components/ResultToc";
import { TableItem } from "../components/TableItem";
import { useConvertResult } from "../hooks/resultContext";
import { paths } from "../routes/paths";

/**
 * 변환 결과 화면.
 * 제목 순서: h1(문서) → h2(쪽) → h3(표·그림·수식). 스크린리더의 제목 이동이 이 순서에 기대므로 건너뛰지 않는다.
 */
export function ResultPage() {
  const { result: response } = useConvertResult();

  // 새로고침했거나 주소로 바로 들어오면 보여 줄 결과가 없으므로 업로드 화면으로 돌려보낸다
  if (!response) {
    return <Navigate to={paths.upload} replace />;
  }

  const { job, provider, result } = response;

  return (
    <>
      <PageHeading title={`${result.lecture} - 표·그래프 설명`}>
        {result.lecture}: 표·그래프 설명
      </PageHeading>
      <p className="lead">
        전체 {result.n_pages}쪽에서 표 {result.n_tables}개, 그래프·그림 {result.n_figures}개, 수식{" "}
        {result.n_formulas}개를 찾았습니다. 쪽은 제목2, 표·그림·수식은 제목3이라 제목 단위로 이동할
        수 있습니다.
      </p>

      <ResultActions job={job} />

      {result.pages.length > 0 ? (
        <ResultToc pages={result.pages} />
      ) : (
        // 화면과 함께 처음부터 보이는 글이라 role="alert"를 쓰지 않는다 (제목 읽기를 끊지 않게)
        <p className="error">
          이 PDF에서는 표, 그래프, 수식을 찾지 못했습니다. 스캔한 PDF이거나 그림이 아주 작을 수
          있습니다.
        </p>
      )}

      {result.pages.map((page) => (
        <section key={page.number} className="page" aria-labelledby={`p${page.number}`}>
          <h2 id={`p${page.number}`}>
            {page.number}쪽: {page.title}
          </h2>
          {page.tables.map((table) => (
            <TableItem key={table.no} table={table} />
          ))}
          {page.figures.map((figure) => (
            <FigureItem
              key={figure.no}
              figure={figure}
              lecture={result.lecture}
              pageNumber={page.number}
            />
          ))}
          {page.formulas.map((formula) => (
            <FormulaItem
              key={formula.no}
              formula={formula}
              lecture={result.lecture}
              pageNumber={page.number}
            />
          ))}
        </section>
      ))}

      <p className="help">그래프 설명 방식: {provider}. AI 설명은 틀릴 수 있습니다.</p>
    </>
  );
}
