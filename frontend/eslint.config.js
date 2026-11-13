import js from "@eslint/js";
import globals from "globals";
import jsxA11y from "eslint-plugin-jsx-a11y";
import reactHooks from "eslint-plugin-react-hooks";
import reactRefresh from "eslint-plugin-react-refresh";
import tseslint from "typescript-eslint";

export default tseslint.config(
  { ignores: ["dist", "node_modules"] },
  {
    files: ["**/*.{ts,tsx}"],
    extends: [
      js.configs.recommended,
      ...tseslint.configs.recommended,
      // 접근성 검사: 이 서비스의 핵심이라 권장 규칙을 모두 켠다
      jsxA11y.flatConfigs.recommended,
    ],
    languageOptions: {
      ecmaVersion: 2020,
      globals: globals.browser,
    },
    plugins: {
      "react-hooks": reactHooks,
      "react-refresh": reactRefresh,
    },
    rules: {
      ...reactHooks.configs.recommended.rules,
      "react-refresh/only-export-components": ["warn", { allowConstantExport: true }],
      // 가로로 넘치는 표는 키보드로 스크롤할 수 있어야 해서 role="region" + tabIndex=0을 쓴다.
      // 기본 규칙은 이것을 막으므로 region 역할만 허용한다.
      "jsx-a11y/no-noninteractive-tabindex": [
        "error",
        { tags: [], roles: ["tabpanel", "region"], allowExpressionValues: true },
      ],
    },
  },
  // 구조 규칙: 화면은 Backend의 "/api..." 주소만 부르고, 서버 요청은 src/api/ 한 곳에서만 한다.
  // 사람이 기억하지 않아도 lint가 막도록 규칙으로 둔다(.claude/rules/coding.md 1절).
  {
    files: ["src/**/*.{ts,tsx}"],
    rules: {
      "no-restricted-imports": [
        "error",
        {
          paths: [
            {
              name: "axios",
              message: "서버 요청은 src/api/ 안의 함수로만 합니다. 필요한 함수를 src/api/에 만들어 불러오세요.",
            },
          ],
        },
      ],
      "no-restricted-globals": [
        "error",
        {
          name: "fetch",
          message: "서버 요청은 src/api/ 안의 함수(axios)로만 합니다.",
        },
      ],
      "no-restricted-syntax": [
        "error",
        {
          selector: "Literal[value=/^(https?|wss?):/i]",
          message:
            "화면 코드에 서버 주소를 직접 쓰지 않습니다. 요청은 상대 주소 \"/api...\"로 Backend에만 보냅니다(Core를 직접 부르지 않기).",
        },
        {
          selector: "TemplateElement[value.raw=/^(https?|wss?):/i]",
          message:
            "화면 코드에 서버 주소를 직접 쓰지 않습니다. 요청은 상대 주소 \"/api...\"로 Backend에만 보냅니다(Core를 직접 부르지 않기).",
        },
      ],
    },
  },
  {
    // 서버 요청을 맡는 곳: 여기서만 axios를 쓸 수 있다
    files: ["src/api/**/*.{ts,tsx}"],
    rules: { "no-restricted-imports": "off" },
  },
);
