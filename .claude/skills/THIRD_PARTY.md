# 외부에서 가져온 파일과 라이선스

`.claude/` 안의 아래 파일들은 공개 저장소에서 가져온 것이다. 라이선스 조건에 따라 원본의 `LICENSE`(와 `NOTICE`)를 함께 둔다.

## 원문 그대로 둔 것

| 폴더 | 원본 | 원본 커밋 | 라이선스 | 가져온 파일 | 넣은 날 |
|---|---|---|---|---|---|
| `skills/break-ui/` | [emilkowalski/skills](https://github.com/emilkowalski/skills) `skills/break-ui` | `2d228630ba1446365f614a108cb8252f1feda202` | MIT (`break-ui/LICENSE`) | `SKILL.md`, `CATALOG.md` | 2026-11-13 |
| `skills/owasp-security/` | [agamm/claude-code-owasp](https://github.com/agamm/claude-code-owasp) `.claude/skills/owasp-security` | `8ac7965caa212b4a850aff8d3df0081ab3fa9eed` | MIT (`owasp-security/LICENSE`) | `SKILL.md`, `reference/` 4개 | 2026-11-13 |
| `skills/tdd/` | [mattpocock/skills](https://github.com/mattpocock/skills) `skills/engineering/tdd` | `49dd158d1076134a641b33efb035946536778336` | MIT (`tdd/LICENSE`) | `SKILL.md`, `tests.md`, `mocking.md` | 2026-11-13 |
| `skills/requesting-code-review/` | [obra/superpowers](https://github.com/obra/superpowers) `skills/requesting-code-review` | `22f0b463e7a5e579904dd6211a520321035526f7` | MIT (`requesting-code-review/LICENSE`) | `SKILL.md`, `code-reviewer.md` | 2026-11-14 |
| `skills/impeccable-review/reference/` | [pbakaus/impeccable](https://github.com/pbakaus/impeccable) `plugin/skills/impeccable/reference` (v4.8.0) | `4f956490f0056ae1ff5ea80372cf56e83c001d3c` | Apache-2.0 (`impeccable-review/LICENSE`, 제3자 고지 `impeccable-review/NOTICE.md`) | 45개 중 9개: `audit` `critique` `polish` `harden` `clarify` `typeset` `colorize` `layout` `adapt` | 2026-11-13 |

## 가져와서 고친 것

| 파일 | 원본 | 원본 버전 | 라이선스 | 무엇을 고쳤나 |
|---|---|---|---|---|
| `skills/impeccable-review/SKILL.md` | [pbakaus/impeccable](https://github.com/pbakaus/impeccable) `plugin/skills/impeccable/SKILL.md` | `4f956490f0056ae1ff5ea80372cf56e83c001d3c` (v4.8.0) | Apache-2.0 (`impeccable-review/LICENSE`) | 점검에 쓰는 부분만 남기고 이 프로젝트의 규칙을 더했다. 바꾼 곳은 그 파일 맨 아래에 있다 |
| `hooks/secret_rules.py` | [gitleaks/gitleaks](https://github.com/gitleaks/gitleaks) `config/gitleaks.toml` | `83d9cd684c87d95d656c1458ef04895a7f1cbd8e` (v8.30.1) | MIT (`hooks/LICENSE-gitleaks`) | 규칙 222개 중 16개를 파이썬 값으로 옮겼다. 다른 점은 그 파일 맨 위에 있다 |

원본 스킬의 실행 파일 · 훅 · 스크립트는 가져오지 않았다(내려받은 실행 파일을 돌리는 방식이라서). gitleaks도 도구는 설치하지 않고 규칙만 옮겼다.

## 지킬 것

- **원문 그대로 둔 파일은 고치지 않는다.** 이 프로젝트에서 쓰는 법은 `.claude/rules/coding.md`에 적는다.
  그래야 원본을 다시 받아도 우리 설명이 사라지지 않는다.
- **고친 파일은 "바꾼 곳"을 그 파일 안에 적어 둔다.** Apache-2.0은 고친 파일에 바꿨다는 표시를 요구한다. 더 고치면 그 목록도 같이 고친다.
- **`LICENSE` · `NOTICE.md` · `LICENSE-gitleaks`를 지우지 않는다.** 폴더를 옮기거나 일부만 가져가도 같이 가져간다.
- **새 버전을 받을 때**는 폴더째 다시 복사하고 위 표의 커밋 · 파일 목록을 고친다.
- **새 외부 파일을 넣을 때**는 먼저 사용자에게 말하고, 라이선스를 확인한 뒤 이 표에 한 줄을 더한다.
  실행 파일을 내려받거나 설치하는 스킬은 넣지 않는다.
