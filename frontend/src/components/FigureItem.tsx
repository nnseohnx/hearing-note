import type { ResultFigure } from "../types/api";
import { gwa, reportMailto, valueSentences } from "../utils/text";
import { DataTable } from "./DataTable";
import { GraphSound } from "./GraphSound";
import { SpeakButton } from "./SpeakButton";

interface FigureItemProps {
  figure: ResultFigure;
  /** 오류 신고 메일 제목에 넣을 강의 제목과 쪽 번호 */
  lecture: string;
  pageNumber: number;
  /** 오류 신고 메일을 받을 주소 (비어 있으면 받는 사람 없이 열림) */
  reportTo?: string;
}

/** 값 표의 caption에 붙이는 '값을 얻은 방법'. (내려받기 HTML의 result.html 과 같은 문장) */
const DATA_SOURCE_TEXT: Record<ResultFigure["data_source"], string> = {
  label: "그림에 적힌 숫자를 옮긴 값, 원본 글자로 확인함",
  image: "AI가 이미지 속 글자를 읽어 옮긴 값, 원본 글자로 확인하지 못함",
  estimate: "AI가 그래프를 보고 어림한 값, 원본으로 확인하지 못함",
  none: "숫자 없이 AI가 그림에서 읽은 글자를 정리함",
};

/** 결과 화면의 그림(그래프) 하나: 요약 제목, 접어 둔 상세 설명, 읽은 값 표 */
export function FigureItem({ figure, lecture, pageNumber, reportTo = "" }: FigureItemProps) {
  const headingId = `f${figure.no}`;
  const warnSentences = figure.warn_sentences ?? [];
  const missedText = figure.missed_text ?? [];
  const unfound = figure.evidence_unfound ?? [];
  const reportSubject = `[들리는 강의노트 오류 신고] ${lecture} ${pageNumber}쪽 그림 ${figure.no}`;

  // 그래프의 값은 글(상세 설명 + 값 한 줄씩)로 먼저 듣고, 표는 필요할 때 펼친다.
  // 사진으로 찍힌 '표' 그림만은 표 자체가 내용이라 지금처럼 바로 보여 준다.
  const isTable = figure.kind === "표";
  const hasValues = figure.data.length > 1;
  const valueLines = hasValues && !isTable ? valueSentences(figure.data) : [];

  const valueTable = (
    <DataTable
      caption={`그림 ${figure.no}에서 읽은 값 (${DATA_SOURCE_TEXT[figure.data_source]})`}
      regionLabel={`그림 ${figure.no}에서 읽은 값 표`}
      rows={figure.data}
      rowHeader
    />
  );

  return (
    <article className="item" aria-labelledby={headingId}>
      <h3 id={headingId} tabIndex={-1}>
        그림 {figure.no} ({figure.kind}): {figure.summary}
      </h3>
      {/* 앞에서 나온 그림과 똑같으면 알려 주고, 기억하지 않아도 되게 설명 전체를 이 자리에도 둔다 */}
      {figure.same_as && (
        <p className="same">
          {figure.same_as.page}쪽 그림 {figure.same_as.no}
          {gwa(figure.same_as.no)} 같은 그림입니다. 설명도 같으며, 아래 상세 설명에 다시 적었습니다.{" "}
          <a href={`#f${figure.same_as.no}`}>
            {figure.same_as.page}쪽 그림 {figure.same_as.no} 설명으로 가기
          </a>
        </p>
      )}
      {/* 같은 원본 그림을 쓴 그림(표시를 더했거나 크기·자리만 바뀜): 처음 설명을 기억하며 들을 수 있게 달라진 점을 먼저 */}
      {figure.based_on && (
        <p className="same">
          {figure.based_on.page}쪽 그림 {figure.based_on.no}
          {gwa(figure.based_on.no)} 같은 원본 그림을 쓴 그림입니다.{" "}
          <a href={`#f${figure.based_on.no}`}>
            {figure.based_on.page}쪽 그림 {figure.based_on.no} 처음 설명으로 가기
          </a>
        </p>
      )}
      {figure.based_on && figure.changes && (
        <p className="say">
          <strong>달라진 점:</strong> {figure.changes}
        </p>
      )}
      {/* 원본 글에서 찾지 못한 숫자는 숨기지 않고 "확인 필요"로 알려 준다 */}
      {figure.warn.length > 0 && (
        <div className="warn">
          {figure.data_source === "image" ? (
            // 글자 없는 이미지: 원본 글자가 없어 AI가 이미지에서 받아 적은 글자와 대조했다 (내려받기 result.html 과 같은 문장)
            // 숫자 목록 뒤에 조사를 붙이지 않는다. '17은(는)'처럼 두 가지를 다 읽으면 듣기 어렵다
            <p>
              <strong>확인 필요:</strong> AI가 이미지에서 받아 적은 글자에도 없는 숫자가 설명이나 값 표에
              있습니다: {figure.warn.join(", ")}. 지어낸 숫자일 수 있으니 원본 이미지로 확인해 주세요.
            </p>
          ) : (
            <p>
              <strong>확인 필요:</strong> 원본 글에서 찾지 못한 숫자가 설명에 있습니다:{" "}
              {figure.warn.join(", ")}. AI가 그래프를 보고 읽은 값일 수 있으니 주의하세요.
            </p>
          )}
          {/* 어느 문장을 의심해야 하는지 알 수 있게, 그 숫자가 나온 설명 문장을 함께 보여 준다 */}
          {warnSentences.length > 0 && (
            <>
              <p>그 숫자가 나온 설명 문장:</p>
              <ul>
                {warnSentences.map((sentence, index) => (
                  <li key={index}>{sentence}</li>
                ))}
              </ul>
            </>
          )}
        </div>
      )}
      {figure.checks.length > 0 && (
        <div className="warn">
          <p>
            <strong>확인 필요:</strong> 설명과 값 표가 서로 맞지 않는 곳이 있습니다.
          </p>
          <ul>
            {figure.checks.map((message, index) => (
              <li key={index}>{message}</li>
            ))}
          </ul>
        </div>
      )}
      {figure.note && <p className="note">{figure.note}</p>}
      {/* 그림에 적혀 있는데 AI 설명에 빠진 글은 원본 글자 그대로 덧붙인다 (AI 설명이 실행마다 달라도 그림의 글은 언제나 전한다) */}
      {missedText.length > 0 && (
        <p className="say">
          <strong>그림 속 글 보충:</strong> 그림에 적혀 있지만 설명에 없는 글이 있습니다(원본 글자 그대로):{" "}
          {missedText.map((t) => `“${t}”`).join(", ")}.
        </p>
      )}
      <SpeakButton
        text={`${figure.summary}. ${
          figure.based_on && figure.changes ? `달라진 점: ${figure.changes} ` : ""
        }${figure.detail}${missedText.length > 0 ? ` 그림 속 글 보충: ${missedText.join(", ")}.` : ""}`}
      />
      {/* 요약(제목)을 먼저 듣고, 자세한 설명은 원할 때 펼쳐서 듣는다 */}
      <details className="detail-box">
        <summary>그림 {figure.no} 상세 설명 보기</summary>
        <p className="say">{figure.detail}</p>
        {/* AI 설명이 짧아도 값이 빠지지 않게, 값 표를 한 줄씩 글로 읽어 준다 (AI를 부르지 않음) */}
        {valueLines.length > 0 && (
          <>
            <p className="say">
              <strong>값을 하나씩 읽으면:</strong>
            </p>
            <ul className="value-lines">
              {valueLines.map((line, index) => (
                <li key={index}>{line}</li>
              ))}
            </ul>
          </>
        )}
      </details>

      {/* 상세 설명을 펼치지 않고도 값 한 줄씩 전체를 한 번에 듣기 (읽어주기를 켰을 때만 보인다) */}
      {valueLines.length > 0 && (
        <SpeakButton
          text={`그림 ${figure.no}의 값. ${valueLines.join(". ")}`}
          label={`그림 ${figure.no} 값 전체 듣기`}
        />
      )}

      {/* 값 표의 숫자를 음 높이로 들려준다. 추세를 귀로 느끼게 (AI를 부르지 않음) */}
      {hasValues && !isTable && <GraphSound rows={figure.data} label={`그림 ${figure.no}`} />}

      {hasValues &&
        (isTable && !figure.same_as ? (
          valueTable
        ) : (
          // 그래프의 값 표는 접어 둔다: 칸 단위로 확인하고 싶을 때만 펼친다
          <details>
            <summary>
              {figure.same_as
                ? `그림 ${figure.no}에서 읽은 값 표 다시 보기`
                : `그림 ${figure.no}의 값을 표로 보기 (칸 단위로 확인)`}
            </summary>
            {valueTable}
          </details>
        ))}

      {figure.inner_text.length > 0 && (
        // AI 설명이 없을 때(note가 있을 때)는 그림 안 글자가 유일한 단서라서 펼쳐 둔다
        <details open={Boolean(figure.note)}>
          <summary>
            그림 {figure.no} 안에 적힌 글자 ({figure.inner_text.length}줄)
          </summary>
          <ul>
            {figure.inner_text.map((line, index) => (
              <li key={index}>{line}</li>
            ))}
          </ul>
        </details>
      )}
      {figure.evidence.length > 0 && (
        <details>
          <summary>그림 {figure.no} 설명의 근거 문장</summary>
          <ul>
            {figure.evidence.map((sentence, index) => (
              <li key={index}>{sentence}</li>
            ))}
          </ul>
        </details>
      )}
      {/* 근거를 뺀 것만으로는 "확인 필요"를 붙이지 않는다. 뺀 문장을 그대로 보여 주어 스스로 판단하게 한다.
          숫자는 따로 원본과 대조했고, 맞지 않으면 위에 "확인 필요"로 알린다 */}
      {figure.evidence_dropped > 0 && (
        <details>
          <summary>
            그림 {figure.no} 원본에서 찾지 못한 근거 문장 ({figure.evidence_dropped}개)
          </summary>
          <p className="help">
            AI가 든 근거 문장 {figure.evidence_dropped}개를 원본 글에서 그대로 찾지 못해 근거 목록에서 뺐습니다. 설명
            속 숫자는 이와 따로 원본과 대조했습니다
            {figure.warn.length === 0 && "(원본에 없는 숫자는 없었습니다)"}.
          </p>
          {unfound.length > 0 && (
            <ul>
              {unfound.map((sentence, index) => (
                <li key={index}>{sentence}</li>
              ))}
            </ul>
          )}
        </details>
      )}
      <details className="img-box">
        <summary>그림 {figure.no} 원본 이미지 보기 (저시력 사용자용)</summary>
        <img src={figure.img} alt={`그림 ${figure.no} 원본. 내용은 위 설명과 같습니다.`} />
      </details>
      <p className="report">
        <a href={reportMailto(reportSubject, reportTo, figure.summary)}>그림 {figure.no} 설명 오류 신고</a>
      </p>
    </article>
  );
}
