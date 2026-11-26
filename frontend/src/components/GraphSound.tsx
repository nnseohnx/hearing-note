import { useEffect, useMemo, useRef, useState } from "react";
import { useAnnounce } from "../hooks/settingsContext";
import type { Rows } from "../types/api";
import { buildSeries, canPlaySound, endMessage, playSeries, startMessage } from "../utils/sonify";

interface GraphSoundProps {
  /** 값 표 (첫 행 머리글, 첫 열 항목 이름) */
  rows: Rows;
  /** 안내 문장 앞에 붙일 이름. 예: "그림 3" */
  label: string;
}

/**
 * "그래프 소리로 듣기" 단추 묶음. 값 표의 숫자 열마다 단추 하나.
 * 누를 때만 소리를 내고(자동 재생 없음), 시작 전과 끝난 뒤에 알림 영역으로 알려 준다.
 * 숫자 열이 없거나 브라우저가 소리 만들기를 지원하지 않으면 아무것도 보여 주지 않는다.
 */
export function GraphSound({ rows, label }: GraphSoundProps) {
  const series = useMemo(() => buildSeries(rows), [rows]);
  const [playing, setPlaying] = useState<number | null>(null);
  const stopRef = useRef<(() => void) | null>(null);
  const announce = useAnnounce();

  // 다른 화면으로 떠날 때 소리가 계속 나지 않게 멈춘다
  useEffect(() => () => stopRef.current?.(), []);

  if (series.length === 0 || !canPlaySound()) return null;

  function handleClick(index: number) {
    const wasPlaying = playing;
    stopRef.current?.();
    stopRef.current = null;
    setPlaying(null);
    // 듣고 있던 단추를 다시 누르면 멈추기만 한다
    if (wasPlaying === index) {
      announce("소리를 멈췄습니다.");
      return;
    }
    const chosen = series[index];
    announce(startMessage(label, chosen));
    setPlaying(index);
    stopRef.current = playSeries(
      chosen,
      () => {
        stopRef.current = null;
        setPlaying(null);
        announce(endMessage(chosen));
      },
      // 다른 그림의 소리 단추가 눌려 끊겼을 때: 이 단추 글자만 되돌린다
      () => {
        stopRef.current = null;
        setPlaying(null);
      },
    );
  }

  return (
    <div className="graph-sound" role="group" aria-label={`${label} 그래프 소리로 듣기`}>
      <p className="help">
        {label}의 값을 소리로 들려줍니다. 높은 음일수록 큰 값이고, 소리는 왼쪽 귀에서 오른쪽 귀로 움직입니다.
      </p>
      {series.map((item, index) => (
        <button type="button" key={item.name + index} onClick={() => handleClick(index)}>
          {playing === index ? `멈추기 (${item.name})` : `${item.name} 소리로 듣기 (값 ${item.points.length}개)`}
        </button>
      ))}
    </div>
  );
}
