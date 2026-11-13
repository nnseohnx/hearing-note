/// <reference types="vite/client" />

// .env 파일에서 읽는 환경변수의 이름과 타입 (값은 모두 선택 사항)
interface ImportMetaEnv {
  readonly VITE_API_BASE_PATH?: string;
  readonly VITE_ROUTE_BASE_PATH?: string;
  readonly VITE_DEV_BACKEND_URL?: string;
  readonly VITE_TOKEN_STORAGE_KEY?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
