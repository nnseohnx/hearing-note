// 회귀 시험: 업로드 화면의 파일 칸 오류 문장 (NVDA 테스트 2026-11-26 상위 문제 4)
// 돌리기: npm test
import assert from "node:assert/strict";
import { test } from "node:test";
import { MAX_UPLOAD_BYTES, pdfFileError } from "../src/utils/upload.ts";

test("파일을 고르지 않으면 고른 파일이 없다고 말한다", () => {
  assert.match(pdfFileError(new File([], "")), /아직 고른 파일이 없습니다/);
  assert.match(pdfFileError(null), /아직 고른 파일이 없습니다/);
});

test("PDF가 아니면 고른 파일 이름과 이유(PDF만 올릴 수 있음)를 말한다", () => {
  const message = pdfFileError(new File(["a,b"], "목록표.csv"));
  assert.match(message, /목록표\.csv/);
  assert.match(message, /PDF가 아닙니다/);
  assert.match(message, /PDF 파일만 올릴 수 있습니다/);
});

test("PDF는 대소문자와 관계없이 통과한다", () => {
  assert.equal(pdfFileError(new File(["%PDF"], "강의.PDF")), "");
});

test("250MB 이상이면 크기 때문이라고 말한다", () => {
  const big = new File(["x"], "큰자료.pdf");
  Object.defineProperty(big, "size", { value: MAX_UPLOAD_BYTES });
  assert.match(pdfFileError(big), /250MB/);
});
