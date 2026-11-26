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

/**
 * 오류 신고 메일 링크를 만든다. 받는 사람(to)은 서버 설정(HEARING_NOTE_REPORT_EMAIL)에서 온 주소이고,
 * 비어 있으면 받는 사람 없이 열려 사용자가 정한다. '@'는 메일 앱이 알아보도록 그대로 둔다.
 */
export function reportMailto(subject: string, to = ""): string {
  const recipient = encodeURIComponent(to).replace(/%40/g, "@");
  return `mailto:${recipient}?subject=` + encodeURIComponent(subject);
}
