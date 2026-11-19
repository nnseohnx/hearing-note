import { useSettings } from "../hooks/settingsContext";

/** 화면 맨 위의 이름과 화면 설정 단추들 */
export function TopBar() {
  const { contrastOn, toggleContrast, changeScale, speechOn, toggleSpeech, canSpeak } =
    useSettings();

  return (
    <header className="topbar">
      <p className="brand">들리는 강의노트</p>
      {/* 제목(h2)을 두면 본문 h1보다 앞에 나와 제목 순서가 어긋난다. 그래서 이름표로 영역 이름만 알린다 */}
      <section className="settings" aria-label="화면 설정">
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
