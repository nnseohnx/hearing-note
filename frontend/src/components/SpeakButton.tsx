import { useEffect, useState } from "react";
import { useSettings } from "../hooks/settingsContext";

/**
 * "이 설명 소리로 듣기" 단추.
 * 사용자가 위쪽 설정에서 "읽어주기 버튼 보이기"를 켰을 때만 나타나고, 눌렀을 때만 소리를 낸다.
 * (앱이 스스로 소리를 내면 스크린리더의 목소리와 겹치기 때문)
 */
export function SpeakButton({ text }: { text: string }) {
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
      return;
    }
    // 다른 설명을 읽는 중이면 그것을 멈추고 바로 이 설명을 읽는다 (예전에는 멈추기만 해서 두 번 눌러야 했다).
    // 멈춘 쪽 단추는 자기 소리가 끊길 때(onend·onerror) 스스로 "이 설명 소리로 듣기"로 돌아간다
    synth.cancel();

    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = "ko-KR";
    utterance.rate = 1.0;
    utterance.onend = () => setSpeaking(false);
    utterance.onerror = () => setSpeaking(false);
    setSpeaking(true);
    synth.speak(utterance);
  }

  return (
    <button type="button" className="speak" onClick={handleClick}>
      {speaking ? "멈추기" : "이 설명 소리로 듣기"}
    </button>
  );
}
