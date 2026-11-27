import type { ResultDecoration } from "../types/api";
import { gwa } from "../utils/text";

interface DecorationListProps {
  decorations: ResultDecoration[];
  pageNumber: number;
}

/**
 * AI가 장식(로고·배경·꾸밈 사진)으로 판단한 그림을 쪽 끝에 한 줄씩 남긴다.
 * 버리지 않되 제목(h3)은 만들지 않는다: 제목 이동(H 키)이 내용 그림에만 걸리게 하려고.
 */
export function DecorationList({ decorations, pageNumber }: DecorationListProps) {
  // '확인 필요'가 있는 장식 그림이 있으면 펼쳐 둔다: 맨 위 요약의 링크(#d번호)로 와서 바로 들을 수 있게
  const hasWarn = decorations.some((decoration) => (decoration.warn ?? []).length > 0);
  return (
    <details className="deco" open={hasWarn || undefined}>
      <summary>
        {pageNumber}쪽에서 장식으로 본 그림 {decorations.length}개
      </summary>
      <p className="help">
        로고·배경·꾸밈 사진처럼 내용과 관계가 적다고 AI가 판단한 그림입니다. 판단이 틀릴 수 있습니다.
      </p>
      <ul>
        {decorations.map((decoration) => (
          <li key={decoration.no} id={`d${decoration.no}`}>
            장식 그림 {decoration.no} ({decoration.kind}): {decoration.summary}
            {decoration.same_as &&
              ` (${decoration.same_as.page}쪽 장식 그림 ${decoration.same_as.no}${gwa(decoration.same_as.no)} 같은 그림)`}
            {/* 장식 그림의 설명도 원본에 없는 숫자는 숨기지 않고 "확인 필요"로 알린다 */}
            {(decoration.warn ?? []).length > 0 && (
              <p className="warn">
                <strong>확인 필요:</strong> 원본 글에서 찾지 못한 숫자가 설명에 있습니다:{" "}
                {(decoration.warn ?? []).join(", ")}.
              </p>
            )}
            {decoration.detail && (
              <details>
                <summary>
                  장식 그림 {decoration.no} 자세한 설명 (장식 판단이 틀렸을 수 있어 남겨 둠)
                </summary>
                <p>{decoration.detail}</p>
              </details>
            )}
            {decoration.img && (
              <details className="img-box">
                <summary>장식 그림 {decoration.no} 원본 이미지 보기</summary>
                <img
                  src={decoration.img}
                  alt={`장식 그림 ${decoration.no} 원본. 내용은 앞의 한 줄 설명과 같습니다.`}
                />
              </details>
            )}
          </li>
        ))}
      </ul>
    </details>
  );
}
