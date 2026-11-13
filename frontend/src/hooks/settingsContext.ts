import { createContext, useContext } from "react";

/** 화면 설정 값과, 그것을 바꾸는 함수들 */
export interface Settings {
  /** 고대비 화면이 켜져 있는가 */
  contrastOn: boolean;
  toggleContrast: () => void;
  /** 글자 크기를 바꾼다. -1 작게, 0 기본, 1 크게 */
  changeScale: (step: number) => void;
  /** "소리로 듣기" 단추를 보여 줄 것인가 (기본은 꺼짐) */
  speechOn: boolean;
  toggleSpeech: () => void;
  /** 이 브라우저가 소리 내어 읽기를 지원하는가 */
  canSpeak: boolean;
  /** 스크린리더에게 조용히(polite) 알려 줄 문장. 진행 상태와 설정 변경을 모두 여기로 알린다 */
  liveMessage: string;
  announce: (message: string) => void;
}

export const SettingsContext = createContext<Settings | null>(null);

/**
 * 스크린리더에게 진행 상태를 조용히 알리는 함수를 돌려준다. 예: announce("변환 중입니다.")
 * 알림 영역(aria-live)은 Layout에 하나만 있다. 여러 곳에 두면 서로 겹쳐 읽히거나 빠지기 때문에,
 * 화면 어디서든 이 함수 하나로만 알린다.
 */
export function useAnnounce(): (message: string) => void {
  return useSettings().announce;
}

export function useSettings(): Settings {
  const settings = useContext(SettingsContext);
  if (!settings) {
    throw new Error("useSettings는 SettingsProvider 안에서만 쓸 수 있습니다.");
  }
  return settings;
}
