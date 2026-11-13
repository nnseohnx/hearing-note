// 환경변수로 바꿀 수 있는 설정을 한곳에 모아 둔다.
// 값을 비워 두면 || 뒤의 기본값을 쓴다. (비밀값은 여기에 두지 않는다)

/** 주소 끝의 "/"를 뗀다. "/"만 있으면 빈 글자가 된다. */
function trimEndSlash(path: string): string {
  return path.replace(/\/+$/, "");
}

/** Backend API 주소의 앞부분. 브라우저는 항상 "/api"로 시작하는 주소만 부른다. */
export const API_BASE_PATH = trimEndSlash(
  import.meta.env.VITE_API_BASE_PATH || "/api/tools/hearing-note",
);

/** 이 도구의 화면 주소 앞부분. 예: "/tools/hearing-note" */
export const ROUTE_BASE_PATH = trimEndSlash(
  import.meta.env.VITE_ROUTE_BASE_PATH || "/tools/hearing-note",
);

/** 로그인 토큰(JWT)이 localStorage에 저장되어 있는 이름. (확인 필요: 실제 이름은 서비스에 맞춰야 함) */
export const TOKEN_STORAGE_KEY = import.meta.env.VITE_TOKEN_STORAGE_KEY || "accessToken";
