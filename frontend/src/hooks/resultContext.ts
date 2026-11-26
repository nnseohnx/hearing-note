import { createContext, useContext } from "react";
import type { ConvertResponse } from "../types/api";

/** 방금 변환한 결과를 업로드 화면에서 결과 화면으로 넘겨 주는 보관함 */
export interface ResultStore {
  /** 아직 변환한 적이 없으면 null. (이 탭에 보관하므로 새로고침해도 남는다) */
  result: ConvertResponse | null;
  setResult: (result: ConvertResponse | null) => void;
  /** 결과를 이 탭에 보관했는지. false면 새로고침했을 때 결과가 사라진다 (결과가 너무 큼 등) */
  saved: boolean;
}

export const ResultContext = createContext<ResultStore | null>(null);

export function useConvertResult(): ResultStore {
  const store = useContext(ResultContext);
  if (!store) {
    throw new Error("useConvertResult는 ResultProvider 안에서만 쓸 수 있습니다.");
  }
  return store;
}
