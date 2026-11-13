# 외부에서 가져온 스킬과 라이선스

`.claude/skills/` 안의 아래 파일들은 우리가 쓴 것이 아니라 공개 저장소에서 **원문 그대로 복사한** 것이다.
라이선스 조건에 따라 각 폴더에 원본의 `LICENSE`(와 `NOTICE`)를 함께 둔다. 2026-11-13에 넣었다.

| 폴더 | 원본 | 원본 커밋 | 라이선스 | 가져온 파일 |
|---|---|---|---|---|
| `break-ui/` | [emilkowalski/skills](https://github.com/emilkowalski/skills) `skills/break-ui` | `2d228630ba1446365f614a108cb8252f1feda202` | MIT (`break-ui/LICENSE`) | `SKILL.md`, `CATALOG.md` |
| `owasp-security/` | [agamm/claude-code-owasp](https://github.com/agamm/claude-code-owasp) `.claude/skills/owasp-security` | `8ac7965caa212b4a850aff8d3df0081ab3fa9eed` | MIT (`owasp-security/LICENSE`) | `SKILL.md`, `reference/` 4개 |
| `tdd/` | [mattpocock/skills](https://github.com/mattpocock/skills) `skills/engineering/tdd` | `49dd158d1076134a641b33efb035946536778336` | MIT (`tdd/LICENSE`) | `SKILL.md`, `tests.md`, `mocking.md` |
| `impeccable-review/reference/` | [pbakaus/impeccable](https://github.com/pbakaus/impeccable) `plugin/skills/impeccable/reference` (v4.8.0) | `4f956490f0056ae1ff5ea80372cf56e83c001d3c` | Apache-2.0 (`impeccable-review/LICENSE`, 제3자 고지 `impeccable-review/NOTICE.md`) | 45개 중 9개: `audit` `critique` `polish` `harden` `clarify` `typeset` `colorize` `layout` `adapt` |

`impeccable-review/SKILL.md`는 원본이 아니라 **우리가 쓴 안내문**이다(어떤 파일을 언제 읽을지, 우리 접근성 규칙이 먼저라는 것).
원본 스킬의 실행 파일 · 훅 · 스크립트는 가져오지 않았다(내려받은 실행 파일을 돌리는 방식이라서).

## 지킬 것

- **복사한 파일은 고치지 않는다.** 우리 식으로 쓰는 법은 이 표의 파일이 아니라 우리 안내문(`impeccable-review/SKILL.md`,
  `.claude/rules/coding.md` 4절)에 적는다. 그래야 원본을 다시 받아도 우리 설명이 사라지지 않는다.
  Apache-2.0 파일을 꼭 고쳐야 하면, 고친 파일에 "바뀐 곳"을 적어야 한다(라이선스 조건).
- **`LICENSE` · `NOTICE.md`를 지우지 않는다.** 폴더를 옮기거나 일부만 가져가도 같이 가져간다.
- **새 버전을 받을 때**는 폴더째 다시 복사하고 위 표의 커밋 · 파일 목록을 고친다.
- **새 외부 스킬을 넣을 때**는 먼저 사용자에게 말하고, 라이선스를 확인한 뒤 이 표에 한 줄을 더한다.
  실행 파일을 내려받거나 설치하는 스킬은 넣지 않는다.
