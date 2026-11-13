// "맨 처음 열린 화면인가"를 기억한다.
// 처음 열렸을 때는 브라우저와 스크린리더가 알아서 맨 위부터 읽으므로 초점을 옮기지 않고,
// 그 뒤 화면이 바뀔 때만 새 화면의 제목(h1)으로 초점을 옮기기 위해서다.

let firstKey: string | null = null;
let leftFirstScreen = false;

/** locationKey: 리액트 라우터가 화면 이동마다 붙여 주는 고유한 이름(location.key) */
export function isFirstScreen(locationKey: string): boolean {
  if (leftFirstScreen) return false;
  if (firstKey === null) firstKey = locationKey;
  if (locationKey === firstKey) return true;

  leftFirstScreen = true;
  return false;
}
