#!/usr/bin/env bash
# PreToolUse 훅 (Bash · PowerShell): 이미 병합된 PR의 브랜치에 새 커밋을 푸시하면 막는다.
#   왜: PR이 병합된 뒤 그 브랜치에 올린 커밋은 PR에 따라가지 않아서 main에서 조용히 빠진다.
#   막는 조건(모두 참일 때만): 그 브랜치의 PR이 병합됐고, 같은 브랜치에 열린 PR이 없고, 새로 올라갈 커밋이 있다.
#   gh(GitHub CLI)로 PR 상태를 읽지 못하면 막지 않고 경고만 한다.
# git-workflow.md 3절의 "병합된 브랜치에 커밋을 더 올리지 않는다"를 기계로 지키는 훅이다.
. "$(dirname "$0")/common.sh"
mentions push || exit 0

guard merged-push
result=$?
[ $result -eq 3 ] && exit 0   # 파이썬이 없으면 이 확인은 건너뛴다(되돌릴 수 있는 실수라서)
[ $result -eq 0 ] || exit 2
exit 0
