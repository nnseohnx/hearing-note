import type { ResultFormula } from "../types/api";
import { reportMailto } from "../utils/text";
import { SpeakButton } from "./SpeakButton";

interface FormulaItemProps {
  formula: ResultFormula;
  /** 오류 신고 메일 제목에 넣을 강의 제목과 쪽 번호 */
  lecture: string;
  pageNumber: number;
  /** 오류 신고 메일을 받을 주소 (비어 있으면 받는 사람 없이 열림) */
  reportTo?: string;
}

/** 읽기 문장이 이보다 길면 제목에 넣지 않는다. 제목으로 이동(H)할 때마다 긴 문장을 끝까지 듣게 되고,
 * 제목 목록(NVDA+F7)도 훑어보기 어렵다. (수치해석 6장: 100자 넘는 제목 20개, 가장 긴 것 230자) */
const FORMULA_HEADING_MAX = 60;

/**
 * 결과 화면의 수식 하나: 읽는 문장은 한 번만 둔다. 짧으면 제목(h3)에, 길면 제목은 "수식 N"만 두고 바로 아래 문단에.
 * 수식 위에 적힌 이름(label)이 있으면 제목은 "수식 N: 이름", 읽기 문장은 바로 아래 문단에.
 * 구조(MathML)와 원문은 접어 둔다.
 * 뜻이 여러 가지인 기호가 있으면 "맥락으로 고름"(AI가 쪽 글을 보고 후보 중에서 고름) 또는
 * "확인 필요"(고르지 못해 기본 읽기)를 제목(읽기 문장) 바로 뒤에 알리고, 다른 후보는 접어 둔다.
 */
export function FormulaItem({ formula, lecture, pageNumber, reportTo = "" }: FormulaItemProps) {
  const headingId = `m${formula.no}`;
  const reportSubject = `[들리는 강의노트 오류 신고] ${lecture} ${pageNumber}쪽 수식 ${formula.no}`;
  // 뜻이 갈리는 기호: 맥락으로 고른 것(picked)과 고르지 못한 것(unsure)을 따로 알린다
  const choices = formula.choices ?? [];
  const picked = choices.filter((c) => c.chosen_by === "context" && c.chosen !== null);
  const unsure = choices.filter((c) => !picked.includes(c));
  const reasons = [...new Set(unsure.map((c) => c.reason).filter(Boolean))];
  const long = formula.reading.length > FORMULA_HEADING_MAX;
  const label = formula.label ?? "";
  // 수식 위에 적힌 이름이 있으면 제목은 '수식 N: 이름', 읽기는 바로 아래 문단 (무엇의 식인지 먼저 듣는다)
  const heading = label
    ? `수식 ${formula.no}: ${label}`
    : long
      ? `수식 ${formula.no}`
      : `수식 ${formula.no}: ${formula.reading}`;

  return (
    <article className="item" aria-labelledby={headingId}>
      {/* 읽기 문장은 한 곳에만 둔다. 제목과 본문에 같은 문장을 두면 스크린리더가 두 번 읽는다 */}
      <h3 id={headingId} tabIndex={-1}>
        {heading}
      </h3>
      {(label || long) && <p className="say">{formula.reading}</p>}
      {formula.unknown.length > 0 && (
        <p className="warn">
          <strong>확인 필요:</strong> 읽기 규칙에 없는 기호가 있어 읽기가 정확하지 않을 수 있습니다:{" "}
          {formula.unknown.join(", ")}.
        </p>
      )}
      {!formula.ok && (
        <p className="warn">
          <strong>자동 변환 실패:</strong> 이 수식은 규칙으로 읽지 못했습니다. 아래 원문을 확인해
          주세요.
        </p>
      )}
      {picked.map((c, i) => (
        <p className="picked" key={i}>
          {/* 기호(≡ ∘ 등)는 스크린리더가 소리 내지 않을 수 있어서 기본 읽기를 말로 같이 적는다 */}
          <strong>맥락으로 고름:</strong> 뜻이 여러 가지인 기호{" "}
          <code>{c.symbol}</code>(기본 읽기 “{c.neutral}”). 이 쪽의 글을 보고 AI가 “{c.candidates[c.chosen ?? 0]?.meaning}” 뜻으로
          골랐습니다. 근거로 삼은 구절: “{c.evidence}”. AI의 판단은 틀릴 수 있습니다.
        </p>
      ))}
      {unsure.length > 0 && (
        <div className="warn">
          <p>
            <strong>확인 필요:</strong> 뜻이 여러 가지인 기호의 뜻을 고르지 못해 기본 읽기로
            읽었습니다:{" "}
            {unsure.map((c, i) => (
              <span key={i}>
                {i > 0 && ", "}
                <code>{c.symbol}</code>(기본 읽기 “{c.neutral}”)
              </span>
            ))}
            . 다른 뜻으로 읽은 문장은 아래 “다른 읽기 후보”에 있습니다.
          </p>
          {reasons.length > 0 && (
            <ul>
              {reasons.map((why) => (
                <li key={why}>{why}</li>
              ))}
            </ul>
          )}
        </div>
      )}
      <SpeakButton text={formula.reading} />
      {choices.length > 0 && (
        <details>
          <summary>
            수식 {formula.no} 다른 읽기 후보 ({choices.length}곳)
          </summary>
          {choices.map((c, i) => (
            <div key={i}>
              <p>
                기호 <code>{c.symbol}</code>(기본 읽기 “{c.neutral}”)의 뜻 후보{" "}
                {c.candidates.length}개.
                {c.chosen === null && " 고르지 못해 이 자리는 기본 읽기로 읽었습니다."}
              </p>
              <ul>
                {c.candidates.map((cand, j) => (
                  <li key={j}>
                    {cand.meaning}: {cand.reading}
                    {j === c.chosen && " (맥락으로 고른 읽기)"}
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </details>
      )}
      {formula.mathml && (
        <details>
          <summary>수식 {formula.no} 구조로 탐색하기 (MathML, 영어로 읽힐 수 있음)</summary>
          {/* 펼치면 한국어 읽기를 먼저 듣는다. 스크린리더는 아래 MathML을 영어 규칙으로 읽는다 (NVDA 2026.3에서 확인) */}
          <p className="say">
            <strong>한국어 읽기:</strong> {formula.reading}
          </p>
          <p className="help">
            아래 수식은 분수·첨자를 한 부분씩 탐색할 수 있지만, 스크린리더가 영어로 읽습니다. NVDA는 2026.1부터 수식
            읽기 기능(MathCAT)이 들어 있어 따로 설치하지 않아도 되지만, 한국어 규칙이 없어 영어로 읽습니다. 한국어로
            들으려면 위의 한국어 읽기를 들어 주세요.
          </p>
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
        <a href={reportMailto(reportSubject, reportTo, formula.reading)}>수식 {formula.no} 읽기 오류 신고</a>
      </p>
    </article>
  );
}
