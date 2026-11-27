import { useEffect, useState } from "react";
import { useSettings } from "../hooks/settingsContext";

// 지금 소리 내고 있는 단추를 "듣기"로 되돌리는 함수. 단추는 여럿이지만 소리는 하나만 나므로 한곳에 둔다.
// (멈춘 단추가 스스로 돌아오는 onend·onerror 에만 기대면, 그 알림을 주지 않는 브라우저에서 앞 단추가 "멈추기"로 남는다)
let stopCurrent: (() => void) | null = null;

/**
 * "이 설명 소리로 듣기" 단추.
 * 사용자가 위쪽 설정에서 "읽어주기 버튼 보이기"를 켰을 때만 나타나고, 눌렀을 때만 소리를 낸다.
 * (앱이 스스로 소리를 내면 스크린리더의 목소리와 겹치기 때문)
 * label 을 주면 쉴 때 그 글자를 쓴다 (예: "표 1 전체 듣기").
 */
export function SpeakButton({ text, label = "이 설명 소리로 듣기" }: { text: string; label?: string }) {
  const { speechOn, canSpeak } = useSettings();
  const [speaking, setSpeaking] = useState(false);

  // 다른 화면으로 떠날 때 읽던 소리가 계속 나오지 않게 멈춘다
  useEffect(() => {
    return () => {
      if (canSpeak) window.speechSynthesis.cancel();
    };
  }, [canSpeak]);

  if (!speechOn || !canSpeak) return null;

  function handleClick() {
    const synth = window.speechSynthesis;
    // 이 단추가 읽는 중이면 멈추기만 한다
    if (speaking) {
      synth.cancel();
      setSpeaking(false);
      stopCurrent = null;
      return;
    }
    // 다른 설명을 읽는 중이면 그 단추를 되돌리고 소리를 멈춘 뒤, 바로 이 설명을 읽는다 (예전에는 멈추기만 해서 두 번 눌러야 했다)
    stopCurrent?.();
    synth.cancel();

    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = "ko-KR";
    utterance.rate = 1.0;
    const stopThis = () => setSpeaking(false);
    // 소리가 끝나면 이 단추를 되돌린다. 그사이 다른 단추가 읽기 시작했으면 그 단추의 표시는 건드리지 않는다
    utterance.onend = utterance.onerror = () => {
      setSpeaking(false);
      if (stopCurrent === stopThis) stopCurrent = null;
    };
    stopCurrent = stopThis;
    setSpeaking(true);
    synth.speak(utterance);
  }

  return (
    <button type="button" className="speak" onClick={handleClick}>
      {speaking ? "멈추기" : label}
    </button>
  );
}
