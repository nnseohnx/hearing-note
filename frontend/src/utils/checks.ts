import type { ResultFigure, ResultFormula, ResultPage } from "../types/api";

/** 결과 맨 위 "확인 필요" 요약의 링크 하나. 예: { href: "#f2", label: "4쪽 그림 2" } */
export interface CheckTarget {
  href: string;
  label: string;
}

/** 그림에 "확인 필요"가 붙는지: 원본에 없는 숫자(warn)나 설명·값 표가 맞지 않는 점(checks) */
export function figureNeedsCheck(figure: ResultFigure): boolean {
  return figure.warn.length > 0 || figure.checks.length > 0;
}

/**
 * 수식에 "확인 필요"(또는 자동 변환 실패)가 붙는지.
 * FormulaItem 과 같은 기준: 규칙에 없는 기호, 변환 실패, 맥락으로 고르지 못한 기호.
 */
export function formulaNeedsCheck(formula: ResultFormula): boolean {
  const unsure = (formula.choices ?? []).some((c) => !(c.chosen_by === "context" && c.chosen !== null));
  return formula.unknown.length > 0 || !formula.ok || unsure;
}

/**
 * 결과 화면에서 "확인 필요"가 붙은 곳을 쪽 순서대로 모은다. 맨 위 요약에서 하나하나 링크로 알린다.
 * 쪽 알림(notices의 check), 그림, 수식, 장식 그림을 모두 센다. (표는 지금 따로 "확인 필요"를 붙이지 않는다)
 * 그림·수식은 제목(h3)으로, 쪽 알림은 그 쪽 제목(h2)으로, 장식 그림은 쪽 끝 장식 목록의 그 항목(id d번호)으로 간다.
 * 내려받기 HTML(core/app/services/export_html.py 의 _check_targets)과 같은 규칙이다.
 */
export function checkTargets(pages: ResultPage[]): CheckTarget[] {
  const targets: CheckTarget[] = [];
  for (const page of pages) {
    const pageLink = { href: `#p${page.number}`, label: `${page.number}쪽` };
    if ((page.notices ?? []).some((notice) => notice.level === "check")) targets.push(pageLink);
    for (const figure of page.figures) {
      if (figureNeedsCheck(figure)) {
        targets.push({ href: `#f${figure.no}`, label: `${page.number}쪽 그림 ${figure.no}` });
      }
    }
    for (const formula of page.formulas) {
      if (formulaNeedsCheck(formula)) {
        targets.push({ href: `#m${formula.no}`, label: `${page.number}쪽 수식 ${formula.no}` });
      }
    }
    const decorations = (page.decorations ?? []).filter((d) => (d.warn ?? []).length > 0);
    for (const decoration of decorations) {
      targets.push({ href: `#d${decoration.no}`, label: `${page.number}쪽 장식 그림 ${decoration.no}` });
    }
  }
  return targets;
}
