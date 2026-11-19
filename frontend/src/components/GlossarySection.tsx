import type { GlossaryTerm } from "../types/api";
import { pageRanges } from "../utils/text";
import { DataTable } from "./DataTable";

/** 뜻 칸의 글: 어디서 온 뜻인지 함께 밝힌다 (AI 추정과 사전을 구분해 듣게) */
function meaningText(term: GlossaryTerm): string {
  if (term.source === "spell") return "뜻 미확인 (글자를 하나씩 읽음)";
  if (term.source === "ai") return term.meaning ? `${term.meaning} (AI 추정)` : "뜻 미확인 (AI 추정 읽기)";
  return term.meaning;
}

/** 쪽 맨 앞에 붙는 한 줄: "이 쪽의 용어: RNN(알엔엔), σ(시그마)" */
export function PageTerms({ terms, glossary }: { terms: string[]; glossary: GlossaryTerm[] }) {
  if (terms.length === 0) return null;
  const reading = new Map(glossary.map((item) => [item.term, item.reading]));
  return (
    <p className="terms">
      <strong>이 쪽의 용어:</strong>{" "}
      {terms.map((term) => `${term}(${reading.get(term) ?? ""})`).join(", ")}
    </p>
  );
}

/**
 * 용어 읽기 도우미. 스크린리더가 잘못 읽기 쉬운 약어·그리스 문자의 읽는 법과 뜻을 표로 보여 준다.
 * (예: RNN을 "런"으로 읽거나 σ를 건너뛰는 문제)
 */
export function GlossarySection({ glossary, notice }: { glossary: GlossaryTerm[]; notice?: string | null }) {
  if (glossary.length === 0 && !notice) return null;
  const rows = [
    ["용어", "읽는 법", "뜻", "나온 쪽"],
    ...glossary.map((item) => [item.term, item.reading, meaningText(item), pageRanges(item.pages)]),
  ];
  return (
    <section aria-labelledby="glossary-title">
      <h2 id="glossary-title">용어 읽기 도우미 ({glossary.length}개)</h2>
      <p className="help">
        스크린리더가 잘못 읽기 쉬운 영어 약어와 그리스 문자를 모았습니다. 표에서 칸을 옮기며 읽는 법과 뜻을 들을
        수 있고, 각 쪽 맨 앞에도 그 쪽에 나온 용어를 적었습니다.
      </p>
      {notice && (
        <p className="warn">
          <strong>확인 필요:</strong> {notice}
        </p>
      )}
      {glossary.length > 0 && (
        <DataTable
          caption={`용어 ${glossary.length}개: 읽는 법과 뜻`}
          regionLabel="용어 읽기 표, 가로로 스크롤 가능"
          rows={rows}
          rowHeader
        />
      )}
    </section>
  );
}
