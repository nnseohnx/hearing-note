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

// ---- 변환 결과 보관 (이 탭에서만) ----
// 결과 화면에서 새로고침해도 1~2분 걸린 변환을 다시 하지 않게, 결과를 이 탭의 sessionStorage에 둔다.
// sessionStorage는 탭을 닫으면 지워지고 다른 탭과 나누지 않는다. (강의자료 내용을 브라우저에 오래 남기지 않기 위해 localStorage는 쓰지 않는다)
// 그림이 많으면 저장 한도(보통 5MB 안팎)를 넘을 수 있으므로, 실패를 돌려줘서 화면이 알릴 수 있게 한다.
// 이름 끝의 v1은 결과 모양의 판. 결과 모양(ConvertResponse)을 바꾸면 v2로 올려, 예전 모양의 보관본을 읽지 않게 한다
const RESULT_KEY = "hn-result-v1";

/** 결과를 보관한다. 보관하지 못했으면 false. (null이면 지운다) */
export function saveResult(value: unknown): boolean {
  try {
    if (value === null) {
      window.sessionStorage.removeItem(RESULT_KEY);
    } else {
      window.sessionStorage.setItem(RESULT_KEY, JSON.stringify(value));
    }
    return true;
  } catch {
    // 한도를 넘었거나 저장소를 쓸 수 없다. 앞 결과가 남아 있으면 엉뚱한 결과가 다시 보이므로 지운다
    try {
      window.sessionStorage.removeItem(RESULT_KEY);
    } catch {
      // 저장소 자체를 못 쓰면 지울 것도 없다
    }
    return false;
  }
}

/** 보관해 둔 결과. 없거나 읽지 못하거나 모양이 맞지 않으면 null */
export function loadResult<T>(looksRight: (value: unknown) => boolean): T | null {
  try {
    const raw = window.sessionStorage.getItem(RESULT_KEY);
    const value: unknown = raw ? JSON.parse(raw) : null;
    return value !== null && looksRight(value) ? (value as T) : null;
  } catch {
    return null;
  }
}
