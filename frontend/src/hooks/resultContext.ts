import { createContext, useContext } from "react";
import type { ConvertResponse } from "../types/api";

/** 방금 변환한 결과를 업로드 화면에서 결과 화면으로 넘겨 주는 보관함 */
export interface ResultStore {
  /** 아직 변환한 적이 없거나 새로고침을 했으면 null */
  result: ConvertResponse | null;
  setResult: (result: ConvertResponse | null) => void;
}

export const ResultContext = createContext<ResultStore | null>(null);

export function useConvertResult(): ResultStore {
  const store = useContext(ResultContext);
  if (!store) {
    throw new Error("useConvertResult는 ResultProvider 안에서만 쓸 수 있습니다.");
  }
  return store;
}
