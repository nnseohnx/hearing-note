import { Navigate } from "react-router-dom";
import { DecorationList } from "../components/DecorationList";
import { FigureItem } from "../components/FigureItem";
import { FormulaItem } from "../components/FormulaItem";
import { GlossarySection, PageTerms } from "../components/GlossarySection";
import { PageHeading } from "../components/PageHeading";
import { PageNotices } from "../components/PageNotices";
import { ResultActions } from "../components/ResultActions";
import { ResultToc } from "../components/ResultToc";
import { TableItem } from "../components/TableItem";
import { useConvertResult } from "../hooks/resultContext";
import { paths } from "../routes/paths";
import type { ResultPage as ResultPageData } from "../types/api";
import { checkTargets } from "../utils/checks";
import { pageRanges } from "../utils/text";

/** 오류(error) 알림이 있는 쪽 번호. 맨 위에 모아서 알린다. ("확인 필요"는 utils/checks.ts 의 checkTargets) */
function pagesWith(pages: ResultPageData[], level: "error"): number[] {
  return pages
    .filter((page) => (page.notices ?? []).some((notice) => notice.level === level))
    .map((page) => page.number);
}

/** "3쪽, 5쪽" 처럼 쪽 번호마다 그 쪽 제목(h2)으로 가는 링크를 만든다 */
function PageLinks({ numbers }: { numbers: number[] }) {
  return (
    <>
      {numbers.map((number, index) => (
        <span key={number}>
          {index > 0 && ", "}
          <a href={`#p${number}`}>{number}쪽</a>
        </span>
      ))}
    </>
  );
}

/**
 * 변환 결과 화면.
 * 제목 순서: h1(문서) → h2(쪽) → h3(표·그림·수식). 스크린리더의 제목 이동이 이 순서에 기대므로 건너뛰지 않는다.
 */
export function ResultPage() {
  const { result: response, saved } = useConvertResult();

  // 이 탭에서 변환한 적이 없으면(새 탭에서 주소로 바로 들어옴 등) 보여 줄 결과가 없다.
  // 조용히 돌려보내면 왜 첫 화면인지 모르므로, 업로드 화면이 그 이유를 알리게 표시를 넘긴다
  if (!response) {
    return <Navigate to={paths.upload} replace state={{ noResult: true }} />;
  }

  const { job, provider, result } = response;
  const errorPages = pagesWith(result.pages, "error");
  // 쪽 알림뿐 아니라 그림·수식·장식 그림의 "확인 필요"까지 모은다 (그림을 다 읽어야 경고를 찾는 일이 없게)
  const checks = checkTargets(result.pages);
  const timeLimit = result.ai_time_limit;
  const filtered = result.filtered ?? [];
  const nDecorations = result.n_decorations ?? 0;
  const hasItems = result.n_tables + result.n_figures + result.n_formulas > 0;

  return (
    <>
      <PageHeading title={`${result.lecture} - 표·그래프 설명 - 들리는 강의노트`}>
        {result.lecture}: 표·그래프 설명
      </PageHeading>
      <p className="lead">
        전체 {result.n_pages}쪽에서 표 {result.n_tables}개, 그래프·그림 {result.n_figures}개, 수식{" "}
        {result.n_formulas}개를 찾았습니다.{" "}
        {nDecorations > 0 && `장식으로 본 그림 ${nDecorations}개는 각 쪽 끝에 한 줄씩 적었습니다. `}
        쪽은 제목2, 표·그림·수식은 제목3이라 제목 단위로 이동할 수 있습니다.
      </p>
      {!saved && (
        <p className="warn">
          <strong>새로고침하면 사라집니다:</strong> 결과가 커서 브라우저에 보관하지 못했습니다. 다시 볼
          수 있게 아래 "결과를 HTML 파일로 내려받기"로 받아 두세요.
        </p>
      )}
      {/* 빠진 것은 빠졌다고 맨 위에서 먼저 알린다 (조용히 넘어가지 않기) */}
      {timeLimit && (
        // 시간 한도는 오류가 아니다. 이유와 할 일(PDF 나누기)은 여기서 한 번만 말하고, 쪽마다는 짧게 적는다
        <p className="warn">
          <strong>AI 설명을 다 만들지 못했습니다:</strong> {timeLimit.message} 해당 쪽:{" "}
          <PageLinks numbers={timeLimit.pages} />.
        </p>
      )}
      {errorPages.length > 0 && (
        <p className="error">
          <strong>처리하지 못한 곳이 있습니다:</strong> <PageLinks numbers={errorPages} />. 오류가 나서
          빠진 내용이 있으니 각 쪽의 안내와 원본을 함께 확인해 주세요.
        </p>
      )}
      {checks.length > 0 && (
        <p className="warn">
          <strong>확인 필요 {checks.length}곳:</strong>{" "}
          {checks.map((target, index) => (
            <span key={`${target.href}-${target.label}`}>
              {index > 0 && ", "}
              <a href={target.href}>{target.label}</a>
            </span>
          ))}
          . 링크를 누르면 그 자리로 가며, 바로 이어서 "확인 필요" 안내를 들을 수 있습니다.
        </p>
      )}
      {filtered.length > 0 && (
        <details>
          <summary>
            그림이 아니라고 보고 자동으로 거른 것{" "}
            {filtered.reduce((sum, item) => sum + item.count, 0)}개
          </summary>
          <ul>
            {filtered.map((item) => (
              <li key={item.reason}>
                {item.reason} {item.count}개
                {(item.pages ?? []).length > 0 && ` (${pageRanges(item.pages ?? [])})`}
              </li>
            ))}
          </ul>
        </details>
      )}

      <ResultActions job={job} lecture={result.lecture} />

      {/* 약어·그리스 문자의 읽는 법과 뜻 (스크린리더가 RNN을 "런"으로 읽는 문제) */}
      <GlossarySection glossary={result.glossary ?? []} notice={result.glossary_notice} />
      {!result.report_to && hasItems && (
        // 받는 주소를 정하지 않은 서버에서는 오류 신고 메일이 받는 사람 없이 열린다. 그림마다 적지 않고 여기서 한 번만 알린다
        <p className="help">
          표·그림·수식마다 있는 "오류 신고" 링크를 누르면 받는 사람 칸이 빈 메일이 열립니다. 강의 담당자나
          장애학생지원센터의 주소를 적어 보내 주세요. 메일에는 화면에 나온 내용이 미리 적혀 있습니다.
        </p>
      )}

      {hasItems ? (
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
          <PageNotices notices={page.notices ?? []} />
          <PageTerms terms={page.terms ?? []} glossary={result.glossary ?? []} />
          {page.tables.map((table) => (
            <TableItem
              key={table.no}
              table={table}
              lecture={result.lecture}
              pageNumber={page.number}
              reportTo={result.report_to}
            />
          ))}
          {page.figures.map((figure) => (
            <FigureItem
              key={figure.no}
              figure={figure}
              lecture={result.lecture}
              pageNumber={page.number}
              reportTo={result.report_to}
            />
          ))}
          {page.formulas.map((formula) => (
            <FormulaItem
              key={formula.no}
              formula={formula}
              lecture={result.lecture}
              pageNumber={page.number}
              reportTo={result.report_to}
            />
          ))}
          {(page.decorations ?? []).length > 0 && (
            <DecorationList decorations={page.decorations ?? []} pageNumber={page.number} />
          )}
        </section>
      ))}

      <p className="help">그래프 설명 방식: {provider}. AI 설명은 틀릴 수 있습니다.</p>
    </>
  );
}
