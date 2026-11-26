import axios from "axios";
import type { AxiosResponse } from "axios";
import { API_BASE_PATH, TOKEN_STORAGE_KEY } from "../config";
import type { CommonResponse } from "../types/api";

const FALLBACK_MESSAGE = "요청을 처리하지 못했습니다. 잠시 뒤 다시 시도해 주세요.";
const NETWORK_MESSAGE = "서버에 연결하지 못했습니다. 잠시 뒤 다시 시도해 주세요.";
const CANCELED_MESSAGE = "요청을 취소했습니다.";
const CANCELED_CODE = "CANCELED";

/** 화면에 그대로 보여 줄 수 있는 한국어 안내 문장을 담은 오류 */
export class ApiError extends Error {
  status: number | null;
  code: string | null;

  constructor(message: string, status: number | null = null, code: string | null = null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
  }
}

/** 로그인 토큰을 읽는다. 저장소를 못 쓰는 브라우저 설정이면 없는 것으로 본다. */
function readToken(): string | null {
  try {
    return window.localStorage.getItem(TOKEN_STORAGE_KEY);
  } catch {
    return null;
  }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

/** axios 오류를 ApiError로 바꾼다. 서버가 보낸 message가 있으면 그 문장을 쓴다. */
async function toApiError(error: unknown): Promise<ApiError> {
  // 사용자가 취소한 요청(AbortController)은 실패가 아니므로 따로 표시해 둔다
  if (axios.isCancel(error)) return new ApiError(CANCELED_MESSAGE, null, CANCELED_CODE);
  if (!axios.isAxiosError(error)) return new ApiError(FALLBACK_MESSAGE);
  if (!error.response) return new ApiError(NETWORK_MESSAGE);

  let body: unknown = error.response.data;
  // 파일(이미지·HTML)을 받으려던 요청은 오류 내용도 Blob으로 오므로 글자로 바꿔서 읽는다
  if (body instanceof Blob) {
    try {
      body = JSON.parse(await body.text());
    } catch {
      body = null;
    }
  }

  const message = isRecord(body) && typeof body.message === "string" && body.message !== ""
    ? body.message
    : FALLBACK_MESSAGE;
  const code = isRecord(body) && typeof body.code === "string" ? body.code : null;
  return new ApiError(message, error.response.status, code);
}

/** 모든 API 요청이 함께 쓰는 axios. Content-Type은 axios가 요청 내용에 맞게 정하도록 따로 지정하지 않는다. */
export const api = axios.create({ baseURL: API_BASE_PATH });

// 토큰이 있을 때만 Authorization 머리글을 붙인다 (없으면 아무것도 붙이지 않음)
api.interceptors.request.use((config) => {
  const token = readToken();
  if (token) {
    config.headers.set("Authorization", `Bearer ${token}`);
  }
  return config;
});

api.interceptors.response.use(
  (response) => response,
  async (error: unknown) => {
    throw await toApiError(error);
  },
);

/** 공통 응답에서 실제 내용(response.data.data)만 꺼낸다. */
export async function unwrap<T>(request: Promise<AxiosResponse<CommonResponse<T>>>): Promise<T> {
  const response = await request;
  const body = response.data;
  if (!isRecord(body) || body.success === false) {
    const message = isRecord(body) && typeof body.message === "string" && body.message !== ""
      ? body.message
      : FALLBACK_MESSAGE;
    throw new ApiError(message, response.status);
  }
  return body.data;
}

/** catch로 잡은 오류에서 화면에 보여 줄 문장을 꺼낸다. */
export function errorMessage(error: unknown): string {
  return error instanceof ApiError ? error.message : FALLBACK_MESSAGE;
}

/** 사용자가 취소해서 끝난 요청인지 */
export function isCanceled(error: unknown): boolean {
  return error instanceof ApiError && error.code === CANCELED_CODE;
}
