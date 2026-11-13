import { useState } from "react";
import type { ReactNode } from "react";
import { ResultContext } from "../hooks/resultContext";
import type { ConvertResponse } from "../types/api";

/**
 * 변환 결과를 메모리에만 보관한다.
 * 주소(URL)나 브라우저 저장소에 넣지 않으므로, 새로고침하면 결과가 사라지고 업로드 화면으로 돌아간다.
 */
export function ResultProvider({ children }: { children: ReactNode }) {
  const [result, setResult] = useState<ConvertResponse | null>(null);

  return (
    <ResultContext.Provider value={{ result, setResult }}>{children}</ResultContext.Provider>
  );
}
