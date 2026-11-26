/**
 * 긴 문장을 제목에 쓸 수 있게 줄인다. (예전 화면의 truncate(40)과 같은 규칙)
 * - 길이가 length + 5 이하이면 그대로 둔다.
 * - 더 길면 낱말 중간에서 끊지 않고 앞부분만 남긴 뒤 "..."을 붙인다.
 */
export function shorten(text: string, length = 40): string {
  const end = "...";
  if (text.length <= length + 5) return text;

  const head = text.slice(0, length - end.length);
  const lastSpace = head.lastIndexOf(" ");
  const cut = lastSpace === -1 ? head : head.slice(0, lastSpace);
  return cut + end;
}

/** 숫자 뒤에 붙는 조사 '과/와'. 끝자리를 읽은 소리(일·이·삼…)에 받침이 없으면(2·4·5·9) '와'. */
export function gwa(n: number): string {
  return [2, 4, 5, 9].includes(n % 10) ? "와" : "과";
}

/** [1, 2, 3, 7] → "1~3쪽, 7쪽". (내려받기 HTML의 page_ranges 와 같은 규칙) */
export function pageRanges(pages: number[]): string {
  const parts: string[] = [];
  let start: number | null = null;
  pages.forEach((page, index) => {
    if (start === null) start = page;
    if (index + 1 === pages.length || pages[index + 1] !== page + 1) {
      parts.push(start === page ? `${page}쪽` : `${start}~${page}쪽`);
      start = null;
    }
  });
  return parts.join(", ");
}

/** 오류 신고 메일 본문에 옮겨 둘 화면 글의 최대 길이 (메일 링크가 너무 길면 열리지 않는 메일 앱이 있다) */
const REPORT_SHOWN_MAX = 300;

/**
 * 오류 신고 메일 링크를 만든다. 받는 사람(to)은 서버 설정(HEARING_NOTE_REPORT_EMAIL)에서 온 주소이고,
 * 비어 있으면 받는 사람 없이 열려 사용자가 정한다. '@'는 메일 앱이 알아보도록 그대로 둔다.
 * shown: 화면에 나온 설명·읽기. 본문에 "틀린 곳:" 칸과 함께 옮겨 둔다. (빈 메일이 열리면 무엇을 적을지,
 * 받는 쪽은 무엇이 틀렸는지 알 수 없다. 내려받기 HTML의 report_body 와 같은 모양)
 */
export function reportMailto(subject: string, to = "", shown = ""): string {
  const recipient = encodeURIComponent(to).replace(/%40/g, "@");
  const body = shown ? `틀린 곳: \n\n화면에 나온 내용: ${shorten(shown, REPORT_SHOWN_MAX)}` : "";
  return (
    `mailto:${recipient}?subject=` +
    encodeURIComponent(subject) +
    (body ? "&body=" + encodeURIComponent(body) : "")
  );
}

/**
 * 그래프 값 표를 한 줄씩 말로 바꾼다: "PC: 2020년(%) 15.3, 2021년(%) 14.2"
 * (첫 행은 머리글, 첫 열은 항목 이름) 그림의 상세 설명 안에 넣어, 값을 표가 아니라 글로도 듣게 한다.
 * 내려받기 HTML(core/app/templates/result.html)에도 같은 문장이 있다.
 */
export function valueSentences(rows: string[][]): string[] {
  const head = rows[0] ?? [];
  return rows.slice(1).map((row, index) => {
    const name = (row[0] ?? "").trim() || `${index + 1}번째 항목`;
    const parts = row
      .slice(1)
      .map((cell, col) => {
        const value = (cell ?? "").trim();
        const label = (head[col + 1] ?? "").trim();
        return value ? (label ? `${label} ${value}` : value) : "";
      })
      .filter(Boolean);
    return parts.length > 0 ? `${name}: ${parts.join(", ")}` : name;
  });
}
