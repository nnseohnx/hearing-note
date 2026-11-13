import type { DatasetScore } from "../types/api";

/** AI 설명을 정답과 비교한 결과 */
export function ScoreList({ score }: { score: DatasetScore }) {
  // 정답 값이 없으면(null) 숫자를 지어내지 않고 "값 없음"이라고 쓴다
  const recallText =
    score.value_recall === null ? "값 없음" : `${Math.round(score.value_recall * 100)}%`;

  return (
    <>
      <h3>정답과 비교</h3>
      <ul>
        <li>
          정답 값 중 AI가 맞힌 비율: <strong>{recallText}</strong>
        </li>
        <li>
          그래프 종류를 맞게 말했나: <strong>{score.kind_ok ? "예" : "아니요"}</strong>
        </li>
        {score.missed.length > 0 && <li>놓친 값: {score.missed.join(", ")}</li>}
        {score.extra_numbers.length > 0 && (
          <li className="warn">정답에 없는 숫자(확인 필요): {score.extra_numbers.join(", ")}</li>
        )}
      </ul>
    </>
  );
}
