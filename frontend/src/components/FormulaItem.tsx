import type { ResultFormula } from "../types/api";
import { reportMailto, shorten } from "../utils/text";
import { SpeakButton } from "./SpeakButton";

interface FormulaItemProps {
  formula: ResultFormula;
  /** 오류 신고 메일 제목에 넣을 강의 제목과 쪽 번호 */
  lecture: string;
  pageNumber: number;
}

/** 결과 화면의 수식 하나: 읽는 문장을 먼저, 구조(MathML)와 원문은 접어 둔다 */
export function FormulaItem({ formula, lecture, pageNumber }: FormulaItemProps) {
  const headingId = `m${formula.no}`;
  const reportSubject = `[들리는 강의노트 오류 신고] ${lecture} ${pageNumber}쪽 수식 ${formula.no}`;

  return (
    <article className="item" aria-labelledby={headingId}>
      <h3 id={headingId} tabIndex={-1}>
        수식 {formula.no}: {shorten(formula.reading)}
      </h3>
      {formula.unknown.length > 0 && (
        <p className="warn">
          <strong>확인 필요:</strong> 읽기 규칙에 없는 기호 {formula.unknown.join(", ")}이(가) 있어
          읽기가 정확하지 않을 수 있습니다.
        </p>
      )}
      {!formula.ok && (
        <p className="warn">
          <strong>자동 변환 실패:</strong> 이 수식은 규칙으로 읽지 못했습니다. 아래 원문을 확인해
          주세요.
        </p>
      )}
      <p className="say">{formula.reading}</p>
      <SpeakButton text={formula.reading} />
      {formula.mathml && (
        <details>
          <summary>수식 {formula.no} 구조로 탐색하기 (MathML)</summary>
          {/* mathml은 우리 Core가 직접 만들고 특수문자를 처리(escape)한 값이라 그대로 넣는다. 다른 값은 모두 글자로만 보여 준다. */}
          <div className="math" dangerouslySetInnerHTML={{ __html: formula.mathml }} />
        </details>
      )}
      <details>
        <summary>수식 {formula.no} 원문</summary>
        <p>
          <code>{formula.source}</code>
        </p>
      </details>
      <p className="report">
        <a href={reportMailto(reportSubject)}>수식 {formula.no} 읽기 오류 신고</a>
      </p>
    </article>
  );
}
