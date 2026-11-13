import { ROUTE_BASE_PATH } from "../config";

// 화면 주소를 한곳에 모아 둔다. 주소 앞부분이 바뀌어도 여기만 따라 바뀌면 된다.
const base = ROUTE_BASE_PATH; // 예: "/tools/hearing-note" (맨 위 주소를 쓰면 빈 글자)

export const paths = {
  /** PDF 올리기 화면 */
  upload: base || "/",
  /** 변환 결과 화면 */
  result: `${base}/result`,
  /** 차트 데이터(시범) 목록 */
  dataset: `${base}/dataset`,
  /** 차트 하나. 라우터에 등록할 때 쓰는 모양 */
  datasetItemPattern: `${base}/dataset/:id`,
  /** 차트 하나로 가는 실제 주소 */
  datasetItem: (id: string) => `${base}/dataset/${encodeURIComponent(id)}`,
};
