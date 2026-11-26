import { useCallback, useState } from "react";
import type { ReactNode } from "react";
import { ResultContext } from "../hooks/resultContext";
import type { ConvertResponse } from "../types/api";
import { loadResult, saveResult } from "../utils/storage";

/**
 * 변환 결과를 메모리와 이 탭의 sessionStorage에 보관한다.
 * 그래서 결과 화면에서 새로고침해도 결과가 남는다. 탭을 닫으면 지워진다.
 * 결과가 너무 커서 보관하지 못하면 saved가 false가 되고, 결과 화면이 그 사실을 알린다.
 */
export function ResultProvider({ children }: { children: ReactNode }) {
  const [result, setResultState] = useState<ConvertResponse | null>(() =>
    loadResult<ConvertResponse>(),
  );
  const [saved, setSaved] = useState(true);

  const setResult = useCallback((next: ConvertResponse | null) => {
    setResultState(next);
    setSaved(saveResult(next));
  }, []);

  return (
    <ResultContext.Provider value={{ result, setResult, saved }}>{children}</ResultContext.Provider>
  );
}
