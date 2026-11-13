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
  /** 스크린리더에게 조용히(polite) 알려 줄 문장 */
  liveMessage: string;
  announce: (message: string) => void;
}

export const SettingsContext = createContext<Settings | null>(null);

export function useSettings(): Settings {
  const settings = useContext(SettingsContext);
  if (!settings) {
    throw new Error("useSettings는 SettingsProvider 안에서만 쓸 수 있습니다.");
  }
  return settings;
}
