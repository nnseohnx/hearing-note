import type { ResultNotice } from "../types/api";

/**
 * 한 쪽에서 빠졌거나 확인이 필요한 것을 쪽 맨 앞에 보여 준다.
 * 자동 처리가 실패해도 조용히 넘어가지 않기 위한 자리다. (오류는 "처리하지 못함", 조각은 "확인 필요")
 * 화면과 함께 처음부터 보이는 글이라 role="alert"를 쓰지 않는다 (스크린리더가 읽던 내용을 끊지 않게).
 */
export function PageNotices({ notices }: { notices: ResultNotice[] }) {
  return (
    <>
      {notices.map((notice, index) =>
        notice.level === "error" ? (
          <p key={index} className="error">
            <strong>처리하지 못함:</strong> {notice.message}
          </p>
        ) : (
          <div key={index} className="warn">
            <p>
              <strong>확인 필요:</strong> {notice.message}
            </p>
            {notice.items.length > 0 && (
              <details>
                <summary>읽지 않은 줄 {notice.items.length}개 원문 보기</summary>
                <ul>
                  {notice.items.map((line, lineIndex) => (
                    <li key={lineIndex}>
                      <code>{line}</code>
                    </li>
                  ))}
                </ul>
              </details>
            )}
          </div>
        ),
      )}
    </>
  );
}
