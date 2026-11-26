// 회귀 시험: 결과 맨 위 "확인 필요" 요약 (NVDA 테스트 2026-11-26 상위 문제 2)
// 그림·수식·장식 그림의 "확인 필요"도 모은다. 내려받기 HTML은 core/tests/test_check_summary.py 가 같은 규칙을 시험한다.
// 돌리기: npm test
import assert from "node:assert/strict";
import { test } from "node:test";
import type { ResultFigure, ResultFormula, ResultPage } from "../src/types/api.ts";
import { checkTargets } from "../src/utils/checks.ts";

function figure(no: number, extra: Partial<ResultFigure> = {}): ResultFigure {
  return {
    no, kind: "막대그래프", summary: "", detail: "", caption: "", inner_text: [], data: [],
    data_source: "none", evidence: [], evidence_dropped: 0, note: null, warn: [], checks: [], img: "",
    ...extra,
  };
}

function formula(no: number, extra: Partial<ResultFormula> = {}): ResultFormula {
  return { no, source: "", latex: "", reading: "", mathml: "", unknown: [], ok: true, ...extra };
}

function page(number: number, extra: Partial<ResultPage> = {}): ResultPage {
  return { number, title: "", tables: [], figures: [], formulas: [], ...extra };
}

test("그림의 warn·checks와 쪽 알림, 수식, 장식 그림을 쪽 순서대로 모은다", () => {
  const pages = [
    page(1, { figures: [figure(1), figure(2, { warn: ["12"] })] }),
    page(2, {
      notices: [{ level: "check", message: "", items: [] }],
      figures: [figure(3, { checks: ["설명과 값 표가 다릅니다"] })],
      formulas: [formula(1, { unknown: ["∮"] }), formula(2)],
      decorations: [{ no: 1, kind: "사진", summary: "", img: "", warn: ["3"] }],
    }),
  ];
  assert.deepEqual(checkTargets(pages), [
    { href: "#f2", label: "1쪽 그림 2" },
    { href: "#p2", label: "2쪽" },
    { href: "#f3", label: "2쪽 그림 3" },
    { href: "#m1", label: "2쪽 수식 1" },
    { href: "#d1", label: "2쪽 장식 그림 1" },
  ]);
});

test("수식: 변환 실패와 뜻을 고르지 못한 기호도 센다. 맥락으로 고른 것은 세지 않는다", () => {
  const choice = { symbol: "|A|", neutral: "", candidates: [], evidence: "", reason: "" };
  const pages = [
    page(1, {
      formulas: [
        formula(1, { ok: false }),
        formula(2, { choices: [{ ...choice, chosen: null, chosen_by: "neutral" }] }),
        formula(3, { choices: [{ ...choice, chosen: 0, chosen_by: "context" }] }),
      ],
    }),
  ];
  assert.deepEqual(
    checkTargets(pages).map((target) => target.href),
    ["#m1", "#m2"],
  );
});

test("오류 알림(error)만 있는 쪽은 확인 필요로 세지 않는다", () => {
  const pages = [page(1, { notices: [{ level: "error", message: "", items: [] }] })];
  assert.deepEqual(checkTargets(pages), []);
});
