import { Outlet } from "react-router-dom";
import { useSettings } from "../hooks/settingsContext";
import { TopBar } from "./TopBar";

/** 모든 화면이 함께 쓰는 틀: 본문 바로가기, 위쪽 설정 줄, 본문, 알림 영역 */
export function Layout() {
  const { liveMessage } = useSettings();

  return (
    <>
      <a className="skip" href="#main">
        본문 바로가기
      </a>
      <TopBar />
      <main id="main" tabIndex={-1}>
        <Outlet />
      </main>
      {/* 설정을 바꿨을 때 스크린리더에게만 조용히 알려 주는 자리 (눈에는 보이지 않음) */}
      <p id="live" className="sr-only" aria-live="polite">
        {liveMessage}
      </p>
    </>
  );
}
