import type { Rows } from "../types/api";

/**
 * 그래프 값을 소리로 바꾸는 도구 (그래프 소리로 듣기).
 * 값이 클수록 높은 음, 작을수록 낮은 음으로 하나씩 들려주고, 소리는 왼쪽 귀에서 오른쪽 귀로 옮겨 간다.
 * AI를 부르지 않고, 이미 만들어 둔 값 표(첫 행 머리글, 첫 열 항목 이름)만 쓴다.
 *
 * 내려받는 결과 HTML에도 같은 기능이 있다: core/app/static/app.js 의 "그래프 소리로 듣기".
 * 여기 규칙(음 높이, 길이, 안내 문장)을 바꾸면 그쪽도 같이 고친다.
 */

/** 소리로 들려줄 값 하나: 항목 이름, 표에 적힌 글자 그대로, 숫자 */
export interface SoundPoint {
  label: string;
  raw: string;
  value: number;
}

/** 표의 숫자 열 하나 = 소리로 들려줄 묶음 하나 (예: "2020년" 열) */
export interface SoundSeries {
  name: string;
  points: SoundPoint[];
}

/** 한 그림에서 단추를 만들 묶음의 최대 개수. 너무 많으면 단추를 훑는 것만으로 지친다 */
export const MAX_SERIES = 6;

export const LOW_HZ = 220; // 가장 작은 값의 음 (낮은 라)
export const HIGH_HZ = 880; // 가장 큰 값의 음 (두 옥타브 위 라)
export const NOTE_SECONDS = 0.35; // 값 하나를 들려주는 시간
export const GAP_SECONDS = 0.1; // 값 사이의 쉼
/** 누른 뒤 소리 시작까지 기다리는 시간. 스크린리더가 시작 안내를 먼저 읽게 한다 */
export const START_DELAY_SECONDS = 1.2;

/** "1,234", "45.9%", "약 12" 같은 글자에서 숫자를 꺼낸다. 숫자가 없으면 null */
export function parseNumber(cell: string): number | null {
  const match = cell.replace(/,/g, "").match(/-?\d+(?:\.\d+)?/);
  if (!match) return null;
  const value = Number(match[0]);
  return Number.isFinite(value) ? value : null;
}

/** 값 표에서 소리로 들려줄 묶음을 만든다. 숫자가 2개 이상인 열만 쓴다 */
export function buildSeries(rows: Rows): SoundSeries[] {
  const head = rows[0] ?? [];
  const body = rows.slice(1);
  const series: SoundSeries[] = [];
  for (let col = 1; col < head.length; col += 1) {
    const points: SoundPoint[] = [];
    body.forEach((row, index) => {
      const raw = (row[col] ?? "").trim();
      const value = parseNumber(raw);
      if (value !== null) points.push({ label: (row[0] ?? "").trim() || `${index + 1}번째`, raw, value });
    });
    if (points.length >= 2) series.push({ name: head[col]?.trim() || `${col}번째 열`, points });
  }
  return series.slice(0, MAX_SERIES);
}

/** 값을 음 높이(Hz)로 바꾼다. 귀는 음 높이를 배수로 느끼므로 비율(지수)로 나눈다 */
export function pitchFor(value: number, min: number, max: number): number {
  if (max === min) return Math.sqrt(LOW_HZ * HIGH_HZ);
  const ratio = (value - min) / (max - min);
  return LOW_HZ * Math.pow(HIGH_HZ / LOW_HZ, ratio);
}

/** 가장 큰 값과 가장 작은 값 (같은 값이 여럿이면 앞의 것) */
export function extremes(series: SoundSeries): { high: SoundPoint; low: SoundPoint } {
  let high = series.points[0];
  let low = series.points[0];
  for (const point of series.points) {
    if (point.value > high.value) high = point;
    if (point.value < low.value) low = point;
  }
  return { high, low };
}

/** 소리를 내기 전에 알려 줄 문장 */
export function startMessage(label: string, series: SoundSeries): string {
  const first = series.points[0].label;
  const last = series.points[series.points.length - 1].label;
  return `${label} ${series.name}: 값 ${series.points.length}개를 ${first}부터 ${last}까지 소리로 들려줍니다.`;
}

/** 다 들려준 뒤 알려 줄 문장 */
export function endMessage(series: SoundSeries): string {
  const { high, low } = extremes(series);
  return `재생이 끝났습니다. 가장 높은 음은 ${high.label} ${high.raw}, 가장 낮은 음은 ${low.label} ${low.raw}입니다.`;
}

/** 이 브라우저가 소리 만들기(Web Audio)를 지원하는가 */
export function canPlaySound(): boolean {
  return typeof window !== "undefined" && typeof window.AudioContext === "function";
}

/** 지금 소리를 내고 있는 것. 화면 전체에서 한 번에 하나만 들려준다 (두 그래프 소리가 겹치지 않게) */
let active: { stop: () => void; onInterrupt: () => void } | null = null;

/**
 * 묶음 하나를 들려준다. 멈추는 함수를 돌려준다.
 * onEnd는 끝까지 들려줬을 때만 부른다 (멈추기로 끊었을 때는 부르지 않는다).
 * onInterrupt는 다른 단추가 눌려 이 소리가 끊겼을 때 부른다 (단추 글자를 되돌리게).
 */
export function playSeries(series: SoundSeries, onEnd: () => void, onInterrupt: () => void): () => void {
  if (active) {
    const previous = active;
    active = null;
    previous.stop();
    previous.onInterrupt();
  }
  const context = new AudioContext();
  const values = series.points.map((point) => point.value);
  const min = Math.min(...values);
  const max = Math.max(...values);
  const count = series.points.length;
  const start = context.currentTime + START_DELAY_SECONDS;

  series.points.forEach((point, index) => {
    const at = start + index * (NOTE_SECONDS + GAP_SECONDS);
    const oscillator = context.createOscillator();
    oscillator.type = "triangle"; // 부드러운 소리
    oscillator.frequency.value = pitchFor(point.value, min, max);

    // 갑자기 켜지고 꺼지면 '딱' 소리가 나므로 짧게 키웠다 줄인다
    const gain = context.createGain();
    gain.gain.setValueAtTime(0, at);
    gain.gain.linearRampToValueAtTime(0.25, at + 0.03);
    gain.gain.setValueAtTime(0.25, at + NOTE_SECONDS - 0.06);
    gain.gain.linearRampToValueAtTime(0, at + NOTE_SECONDS);

    // 왼쪽(첫 항목)에서 오른쪽(마지막 항목)으로
    const panner = context.createStereoPanner();
    panner.pan.value = count > 1 ? -0.8 + (1.6 * index) / (count - 1) : 0;

    oscillator.connect(gain).connect(panner).connect(context.destination);
    oscillator.start(at);
    oscillator.stop(at + NOTE_SECONDS);
  });

  const totalMs = (START_DELAY_SECONDS + count * (NOTE_SECONDS + GAP_SECONDS)) * 1000 + 100;
  const stop = () => {
    window.clearTimeout(timer);
    void context.close();
  };
  const timer = window.setTimeout(() => {
    void context.close();
    active = null;
    onEnd();
  }, totalMs);

  active = { stop, onInterrupt };
  return () => {
    if (active?.stop === stop) active = null;
    stop();
  };
}
