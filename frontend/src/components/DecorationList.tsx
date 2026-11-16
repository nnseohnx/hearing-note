import type { ResultDecoration } from "../types/api";

interface DecorationListProps {
  decorations: ResultDecoration[];
  pageNumber: number;
}

/**
 * AI가 장식(로고·배경·꾸밈 사진)으로 판단한 그림을 쪽 끝에 한 줄씩 남긴다.
 * 버리지 않되 제목(h3)은 만들지 않는다: 제목 이동(H 키)이 내용 그림에만 걸리게 하려고.
 */
export function DecorationList({ decorations, pageNumber }: DecorationListProps) {
  return (
    <details className="deco">
      <summary>
        {pageNumber}쪽에서 장식으로 본 그림 {decorations.length}개
      </summary>
      <p className="help">
        로고·배경·꾸밈 사진처럼 내용과 관계가 적다고 AI가 판단한 그림입니다. 판단이 틀릴 수 있습니다.
      </p>
      <ul>
        {decorations.map((decoration) => (
          <li key={decoration.no}>
            장식 그림 {decoration.no} ({decoration.kind}): {decoration.summary}
            <details className="img-box">
              <summary>장식 그림 {decoration.no} 원본 이미지 보기</summary>
              <img
                src={decoration.img}
                alt={`장식 그림 ${decoration.no} 원본. 내용은 앞의 한 줄 설명과 같습니다.`}
              />
            </details>
          </li>
        ))}
      </ul>
    </details>
  );
}
