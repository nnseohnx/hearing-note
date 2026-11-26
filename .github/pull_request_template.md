<!-- PR 제목: 타입(범위): 설명  예) fix(그림): Claude 비전 호출 실패 2건 수정
     타입은 feat · fix · docs · refactor · test · chore 중 하나 (.claude/rules/git-workflow.md 7절)
     관련 이슈가 있으면 이 줄 아래에 "Refs #번호"를 적어 주세요. -->

## 무엇을 왜 바꿨나

<!-- 한두 줄, 쉬운 말로 -->

## 건드린 곳

<!-- 고친 폴더. 예) core/app/services/, frontend/src/pages/ -->

## 확인한 것

<!-- 실제로 해 본 것만 체크하고, 돌린 명령과 결과를 적어 주세요. 해당 없는 줄은 지워도 됩니다. -->

- [ ] 바뀐 축의 검증 통과 (core: `poetry run pytest` / frontend: `npm run build`, `npm run lint` / backend: `gradlew build`)
- [ ] 주소·응답 모양을 바꿨으면 `API_SPEC.md`, 환경변수를 바꿨으면 `ENV.template.md`·`tool-manifest.json`도 같이 고쳤다
- [ ] 화면을 바꿨으면 고대비 모드와 글자 200%에서 깨지지 않는다
- [ ] 비밀값(`.env`, API 키)이 들어 있지 않다
- [ ] 코드 리뷰: 받은 지적, 고친 것, 고치지 않은 것과 이유 (건너뛰었으면 그 이유. `.claude/rules/coding.md` 2절)
