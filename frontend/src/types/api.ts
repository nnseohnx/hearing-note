// API_SPEC.md에 적힌 응답 모양을 그대로 옮긴 타입.
// 필드 이름은 Core(파이썬)가 보내는 그대로 snake_case로 둔다.

/** 표 한 장의 내용. 첫 행은 머리글이다. */
export type Rows = string[][];

// ---------- 공통 응답 (확인 필요: 서비스가 정한 정확한 필드를 아직 받지 못한 임시 형식) ----------

/** 성공 응답. 실제 내용은 data에 들어 있다. */
export interface CommonResponse<T> {
  success: boolean;
  code: string;
  message: string;
  data: T;
}

/** 예외 응답. 추가 정보가 없으면 payload는 null이다. */
export interface CommonErrorResponse {
  success: boolean;
  code: string;
  message: string;
  payload: unknown;
}

// ---------- GET /provider ----------

export interface Provider {
  /** "Claude" 또는 "AI 없음(기본 안내)" */
  provider: string;
  ai_enabled: boolean;
}

// ---------- POST /convert ----------

export interface ConvertResponse {
  job: string;
  provider: string;
  result: ConvertResult;
}

export interface ConvertResult {
  lecture: string;
  n_pages: number;
  n_tables: number;
  n_figures: number;
  n_formulas: number;
  /** AI가 장식으로 판단한 그림 수 (n_figures에는 들어가지 않는다) */
  n_decorations?: number;
  /** 변환 시간 한도를 넘어 AI 없이 처리한 것이 있으면 이유·할 일과 그 쪽들. 없으면 null */
  ai_time_limit?: AiTimeLimit | null;
  /** 규칙으로 거른 그림의 이유와 개수 (많은 순) */
  filtered?: FilterCount[];
  /** 용어 읽기 도우미: 스크린리더가 잘못 읽기 쉬운 약어·그리스 문자 (처음 나온 순서) */
  glossary?: GlossaryTerm[];
  /** 용어 뜻을 AI로 찾지 못했을 때 그 이유. 없으면 null */
  glossary_notice?: string | null;
  /** 표·그림·수식·장식 그림·알림이 하나라도 있는 쪽만 들어 있다 */
  pages: ResultPage[];
  /** 오류 신고 메일을 받을 주소. 비어 있으면 받는 사람 없이 메일 창이 열린다 */
  report_to?: string;
}

export interface AiTimeLimit {
  message: string;
  pages: number[];
}

export interface FilterCount {
  /** 예: "여러 쪽에 반복되는 배경·로고" */
  reason: string;
  /** 서로 다른 그림 수 (같은 로고가 여러 쪽에 나와도 1개) */
  count: number;
  /** 나온 쪽 번호 */
  pages?: number[];
}

export interface GlossaryTerm {
  term: string;
  /** 한글 읽는 법 (예: "알엔엔") */
  reading: string;
  /** 짧은 뜻. 모르면 빈 글자 */
  meaning: string;
  /** dict=사전, ai=AI가 강의 맥락으로 붙임, spell=글자를 하나씩 읽은 것(뜻 없음) */
  source: "dict" | "ai" | "spell";
  /** 나온 쪽 */
  pages: number[];
}

export interface ResultPage {
  number: number;
  title: string;
  /** 이 쪽에 나온 용어 (glossary의 term) */
  terms?: string[];
  tables: ResultTable[];
  figures: ResultFigure[];
  formulas: ResultFormula[];
  /** AI가 장식으로 판단한 그림. 제목(h3) 없이 쪽 끝 목록으로 보여 준다 */
  decorations?: ResultDecoration[];
  /** 이 쪽에서 빠졌거나 확인이 필요한 것. 숨기지 않고 쪽 맨 앞에 보여 준다 */
  notices?: ResultNotice[];
}

export interface ResultDecoration {
  /** 문서 전체에서 1부터 센 장식 그림 번호 */
  no: number;
  kind: string;
  summary: string;
  /** AI의 자세한 설명 (장식 판단이 틀렸을 때를 위해 남긴다) */
  detail?: string;
  /** 설명에 나왔지만 원본 글에서 찾지 못한 숫자. "확인 필요"로 보여 준다 */
  warn?: string[];
  /** 앞에서 나온 장식 그림과 똑같으면 처음 나온 곳 (no는 장식 그림 번호) */
  same_as?: SameAs | null;
  /** data: 로 시작하는 이미지 주소. 같은 장식 그림이 다시 나오면 빈 글자 */
  img: string;
}

export interface ResultNotice {
  /** error = 오류가 나서 처리하지 못함, check = 확인 필요, limit = 변환 시간 한도를 넘어 AI 없이 처리함 */
  level: "error" | "check" | "limit";
  message: string;
  /** 예: 읽지 않은 수식 조각의 원문 */
  items: string[];
}

/** 같은 그림이 처음 나온 곳 */
export interface SameAs {
  page: number;
  no: number;
}

export interface ResultTable {
  no: number;
  title: string;
  summary: string;
  /** true이면 각 행의 첫 칸이 행 머리글이다 */
  row_header: boolean;
  is_large: boolean;
  sentences: string[];
  rows: Rows;
}

export interface ResultFigure {
  no: number;
  kind: string;
  summary: string;
  detail: string;
  caption: string;
  inner_text: string[];
  data: Rows;
  /**
   * data 값을 얻은 방법. label=원본 글자로 확인한 값, estimate=AI가 그래프를 보고 어림한 값,
   * image=글자 정보가 없는 이미지에서 AI가 읽어 옮긴 값(원본 글자로 확인 못함), none=값 없음
   */
  data_source: "label" | "estimate" | "image" | "none";
  /** AI가 든 근거 문장 중 AI에게 준 글에서 실제로 찾은 것만 */
  evidence: string[];
  /** AI가 근거라고 들었지만 그 글에서 찾지 못해 뺀 문장 수 (evidence_unfound 의 개수) */
  evidence_dropped: number;
  /** 그 뺀 문장들. '참고'로 그대로 보여 준다("확인 필요"는 아니다). 예전 결과에는 없을 수 있다 */
  evidence_unfound?: string[];
  /** warn 숫자가 나온 설명 문장들. "확인 필요" 옆에 근거로 보여 준다. 예전 결과에는 없을 수 있다 */
  warn_sentences?: string[];
  /** 그림 속 글자 중 AI 설명에 빠진 것(원본 글자 그대로). 설명 뒤에 덧붙여 보여 준다. 예전 결과에는 없을 수 있다 */
  missed_text?: string[];
  /** AI를 쓰지 못했을 때의 안내 문장. 없으면 null */
  note: string | null;
  /** 설명에 나왔지만 원본 글에서 찾지 못한 숫자. 화면에 "확인 필요"로 보여 준다 */
  warn: string[];
  /** 설명 글과 값 표가 서로 맞지 않는 점(문장). 화면에 "확인 필요"로 보여 준다 */
  checks: string[];
  /** data: 로 시작하는 이미지 주소 */
  img: string;
  /** 앞에서 나온 그림과 똑같으면 처음 나온 곳. 설명은 그때 것을 다시 쓴다 */
  same_as?: SameAs | null;
  /** 같은 원본 이미지 위에 표시(화살표·강조 상자)를 더한 그림이면, 그 원본으로 처음 설명한 그림 */
  based_on?: SameAs | null;
  /** based_on 그림과 달라진 점 (AI가 이 그림에서 보이는 것만). 없으면 빈 글자 */
  changes?: string;
}

export interface ResultFormula {
  no: number;
  source: string;
  /** 수식 바로 위에 적힌 이름 ('버블 정렬의 비교 횟수'). 없으면 빈 글자 (예전 결과에는 필드가 없을 수 있다) */
  label?: string;
  latex: string;
  /** 최종 읽기. 맥락으로 고른 후보가 있으면 반영된 문장이다 */
  reading: string;
  /** 구조만 담는다. alttext는 최종 읽기 */
  mathml: string;
  /** 읽기 규칙에 없는 기호 목록 */
  unknown: string[];
  /** false이면 수식 자동 변환 실패 */
  ok: boolean;
  /** 뜻이 갈리는 자리(|A|, ≡ …). 없으면 빈 목록 (예전 결과에는 필드가 없을 수 있다) */
  choices?: FormulaChoice[];
  /** rule=규칙만으로 읽음, context=모든 자리를 맥락으로 고름, neutral=고르지 못한 자리가 있음("확인 필요") */
  chosen_by?: "rule" | "context" | "neutral";
}

/** 수식에서 뜻이 갈리는 자리 하나와, 무엇을 누가 골랐는지 */
export interface FormulaChoice {
  /** 뜻이 갈리는 기호. 예: "|A|", "≡" */
  symbol: string;
  /** 그 자리의 기본(중립) 읽기. 예: "절댓값 A" */
  neutral: string;
  /** 규칙 사전이 만든 후보 (AI가 쓴 문장이 아니다) */
  candidates: FormulaCandidate[];
  /** 고른 후보의 순서(0부터). 고르지 못했으면 null이고 reading은 기본 읽기다 */
  chosen: number | null;
  /** context=쪽 글을 보고 AI가 고름, neutral=고르지 못함 */
  chosen_by: "context" | "neutral";
  /** 고른 근거로 쪽 글에서 그대로 옮긴 구절 (Core가 쪽 글에 있는지 확인한 것만) */
  evidence: string;
  /** 고르지 못한 이유. "확인 필요"와 함께 보여 준다 */
  reason: string;
}

export interface FormulaCandidate {
  /** 뜻 이름. 예: "원소 개수" */
  meaning: string;
  /** 그 자리의 읽기. 예: "A 의 원소 개수" */
  part: string;
  /** 이 후보로 읽은 수식 전체. 예: "A 의 원소 개수 이퀄 3" */
  reading: string;
}

// ---------- GET /dataset ----------

export interface DatasetList {
  total: number;
  provider: string;
  groups: DatasetGroup[];
}

export interface DatasetGroup {
  kind: string;
  items: DatasetListItem[];
}

export interface DatasetListItem {
  id: string;
  title: string;
  category: string;
}

// ---------- GET /dataset/{id} ----------

export interface DatasetDetail {
  provider: string;
  item: DatasetItem;
  nav: DatasetNav;
}

export interface DatasetItem {
  id: string;
  kind: string;
  title: string;
  category: string;
  description: string;
  summary: string[];
  table: Rows;
}

export interface DatasetNav {
  prev: string | null;
  next: string | null;
}

// ---------- POST /dataset/{id}/describe ----------

export interface DatasetDescribe {
  /** AI 키가 없으면 안내 문장이 들어가고 ai와 score는 null이다 */
  error: string | null;
  ai: DatasetAi | null;
  score: DatasetScore | null;
}

export interface DatasetAi {
  kind: string;
  summary: string;
  detail: string;
  data: Rows;
  note: string | null;
}

export interface DatasetScore {
  /** 0~1 사이 숫자. 정답 값이 없으면 null */
  value_recall: number | null;
  kind_ok: boolean;
  found: string[];
  missed: string[];
  extra_numbers: string[];
}
