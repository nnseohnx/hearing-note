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
      {/* 이 앱에 하나뿐인 알림 영역. 진행 상태("변환 중", "변환이 끝났습니다")와 설정 변경을
          스크린리더에게 조용히(polite) 알린다. 읽던 내용을 끊는 assertive는 쓰지 않는다.
          눈에는 보이지 않지만(sr-only) 스크린리더는 읽는다. */}
      <p id="live" className="sr-only" role="status" aria-live="polite" aria-atomic="true">
        {liveMessage}
      </p>
    </>
  );
}
