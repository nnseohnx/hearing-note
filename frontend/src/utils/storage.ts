// 화면 설정(고대비, 글자 크기, 읽어주기)을 브라우저에 기억해 두는 함수.
// 저장 이름은 "hn-contrast", "hn-scale", "hn-speech"이다.
// 사생활 보호 모드처럼 저장소를 못 쓰는 경우에도 화면이 멈추지 않게 try로 감싼다.

export type SettingName = "contrast" | "scale" | "speech";

export function saveSetting(name: SettingName, value: string): void {
  try {
    window.localStorage.setItem("hn-" + name, value);
  } catch {
    // 저장하지 못해도 이번 화면에서는 그대로 쓸 수 있으므로 넘어간다
  }
}

export function loadSetting(name: SettingName): string | null {
  try {
    return window.localStorage.getItem("hn-" + name);
  } catch {
    return null;
  }
}
