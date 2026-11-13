import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import type { ReactNode } from "react";
import { SettingsContext } from "../hooks/settingsContext";
import { loadSetting, saveSetting } from "../utils/storage";

// 글자 크기는 0.9배 ~ 2배 사이로만 바꾼다
function clampScale(scale: number): number {
  return Math.min(2, Math.max(0.9, scale));
}

const canSpeak = "speechSynthesis" in window;

/**
 * 화면 설정(고대비, 글자 크기, 읽어주기)을 보관하고 아래 화면들에 나눠 준다.
 * 원칙: 스크린리더와 충돌하지 않도록 앱이 스스로 소리 내지 않는다.
 *       "읽어주기"는 스크린리더를 쓰지 않는 저시력 사용자를 위한 선택 기능이며 기본은 꺼져 있다.
 */
export function SettingsProvider({ children }: { children: ReactNode }) {
  const [contrastOn, setContrastOn] = useState(() => loadSetting("contrast") === "high");
  const [scale, setScale] = useState(() =>
    clampScale(parseFloat(loadSetting("scale") ?? "") || 1),
  );
  const [speechOn, setSpeechOn] = useState(() => loadSetting("speech") === "on");
  const [liveMessage, setLiveMessage] = useState("");
  const announceTimer = useRef<number | undefined>(undefined);

  // 화면이 그려지기 전에 적용해서, 고대비 사용자가 밝은 화면을 잠깐 보는 일을 막는다
  useLayoutEffect(() => {
    document.documentElement.setAttribute("data-contrast", contrastOn ? "high" : "normal");
  }, [contrastOn]);

  useLayoutEffect(() => {
    document.documentElement.style.setProperty("--scale", String(scale));
    saveSetting("scale", String(scale));
  }, [scale]);

  useEffect(() => {
    return () => window.clearTimeout(announceTimer.current);
  }, []);

  // 같은 문장을 다시 알려도 스크린리더가 읽도록, 한 번 비웠다가 잠시 뒤에 채운다
  const announce = useCallback((message: string) => {
    setLiveMessage("");
    window.clearTimeout(announceTimer.current);
    announceTimer.current = window.setTimeout(() => setLiveMessage(message), 50);
  }, []);

  function toggleContrast() {
    const on = !contrastOn;
    setContrastOn(on);
    saveSetting("contrast", on ? "high" : "normal");
    announce(on ? "고대비 화면을 켰습니다." : "고대비 화면을 껐습니다.");
  }

  function changeScale(step: number) {
    const next = step === 0 ? 1 : clampScale(scale + step * 0.15);
    setScale(next);
    announce("글자 크기 " + Math.round(next * 100) + "퍼센트");
  }

  function toggleSpeech() {
    const on = !speechOn;
    setSpeechOn(on);
    saveSetting("speech", on ? "on" : "off");
    // 끄는 순간 읽던 소리도 바로 멈춘다
    if (!on && canSpeak) window.speechSynthesis.cancel();
    announce(
      on
        ? "각 설명 아래에 소리로 듣기 단추를 보여 줍니다. 스크린리더를 쓰는 중이면 꺼 두세요."
        : "소리로 듣기 단추를 숨겼습니다.",
    );
  }

  return (
    <SettingsContext.Provider
      value={{
        contrastOn,
        toggleContrast,
        changeScale,
        speechOn,
        toggleSpeech,
        canSpeak,
        liveMessage,
        announce,
      }}
    >
      {children}
    </SettingsContext.Provider>
  );
}
