// Backend API를 부르는 함수 모음. 주소와 응답 모양은 API_SPEC.md를 따른다.
import { api, unwrap } from "./client";
import type {
  ConvertResponse,
  DatasetDescribe,
  DatasetDetail,
  DatasetList,
  Provider,
} from "../types/api";

/** 지금 그림 설명에 쓰는 방식(AI 종류) */
export function fetchProvider(): Promise<Provider> {
  return unwrap<Provider>(api.get("/provider"));
}

/**
 * PDF를 올려 표·그림·수식 설명을 만든다. form에는 pdf(파일)와 lecture(글자)가 들어 있다.
 * signal로 기다리기를 멈출 수 있다(취소 단추). 서버 쪽 변환은 멈추지 않고 끝까지 돈 뒤 버려진다.
 */
export function convertPdf(form: FormData, signal?: AbortSignal): Promise<ConvertResponse> {
  // FormData를 그대로 넘긴다. Content-Type을 직접 쓰면 파일 경계(boundary)가 빠져 업로드가 깨진다.
  return unwrap<ConvertResponse>(api.post("/convert", form, { signal }));
}

/** 변환 결과 HTML 파일. 인증 머리글이 필요할 수 있어 링크 대신 axios로 받는다. */
export async function fetchResultHtml(job: string): Promise<Blob> {
  const response = await api.get<Blob>(`/results/${encodeURIComponent(job)}/html`, {
    responseType: "blob",
  });
  return response.data;
}

/** 차트 데이터(시범) 목록 */
export function fetchDatasetList(): Promise<DatasetList> {
  return unwrap<DatasetList>(api.get("/dataset"));
}

/** 차트 하나의 정답 설명과 값 표 */
export function fetchDatasetDetail(id: string): Promise<DatasetDetail> {
  return unwrap<DatasetDetail>(api.get(`/dataset/${encodeURIComponent(id)}`));
}

/** 차트 원본 이미지. 인증 머리글이 필요할 수 있어 <img src> 대신 axios로 받는다. */
export async function fetchDatasetImage(id: string): Promise<Blob> {
  const response = await api.get<Blob>(`/dataset/${encodeURIComponent(id)}/image`, {
    responseType: "blob",
  });
  return response.data;
}

/** AI가 차트를 보고 설명을 만들고 정답과 비교한다. */
export function describeDataset(id: string): Promise<DatasetDescribe> {
  return unwrap<DatasetDescribe>(api.post(`/dataset/${encodeURIComponent(id)}/describe`));
}
