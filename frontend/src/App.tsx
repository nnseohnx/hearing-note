import { BrowserRouter } from "react-router-dom";
import { ResultProvider } from "./components/ResultProvider";
import { SettingsProvider } from "./components/SettingsProvider";
import { AppRoutes } from "./routes/AppRoutes";

/** 앱 전체: 화면 설정 → 변환 결과 보관함 → 주소별 화면 순서로 감싼다 */
export function App() {
  return (
    <SettingsProvider>
      <ResultProvider>
        <BrowserRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
          <AppRoutes />
        </BrowserRouter>
      </ResultProvider>
    </SettingsProvider>
  );
}
