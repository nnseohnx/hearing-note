import { useSettings } from "../hooks/settingsContext";

/** 화면 맨 위의 이름과 화면 설정 단추들 */
export function TopBar() {
  const { contrastOn, toggleContrast, changeScale, speechOn, toggleSpeech, canSpeak } =
    useSettings();

  return (
    <header className="topbar">
      <p className="brand">들리는 강의노트</p>
      <section className="settings" aria-labelledby="settings-title">
        <h2 id="settings-title" className="sr-only">
          화면 설정
        </h2>
        <button type="button" id="btn-contrast" aria-pressed={contrastOn} onClick={toggleContrast}>
          고대비
        </button>
        <div className="group" role="group" aria-label="글자 크기">
          <button type="button" aria-label="글자 작게" onClick={() => changeScale(-1)}>
            가−
          </button>
          <button type="button" aria-label="글자 크기 기본" onClick={() => changeScale(0)}>
            가
          </button>
          <button type="button" aria-label="글자 크게" onClick={() => changeScale(1)}>
            가+
          </button>
        </div>
        {/* 소리 내어 읽기를 지원하지 않는 브라우저에서는 단추를 아예 보여 주지 않는다 */}
        {canSpeak && (
          <button type="button" id="btn-speech" aria-pressed={speechOn} onClick={toggleSpeech}>
            읽어주기 버튼 보이기
          </button>
        )}
      </section>
    </header>
  );
}
