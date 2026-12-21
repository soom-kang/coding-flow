Coding Flow Policy 8 수정의 마지막 단계입니다. 4차 재검토에서 크리티컬 결함은 없었습니다. MAJOR 1건과 한 줄짜리 결함 1건만 고치고, 남은 MINOR는 문서로 정리합니다. 이번 작업 뒤에는 별도 재검토 없이 재현 스크립트와 전체 테스트로만 확인하므로, 지시한 범위 밖은 바꾸지 마세요.

> 이전 버전 기록입니다. [현재 사용법](../../../../README.ko.md) · [자료 목록](../../../archive.md)

## 기준과 재현

- 설계 기준: `docs/superpowers/specs/2026-12-17-adaptive-balanced-routing-design.md`
- 재현 스크립트는 모두 `docs/proposals/adaptive-balanced-routing/handoff/repro/`에 있습니다.
  - `probe6r.py`: 저장소 루트에서 `python3 -B <경로>`로 실행합니다. R10을 봅니다.
  - `probe6.py`: repro 폴더에서 `python3 -B -m unittest probe6.Q.test_Q9_P5_accept_flag probe6.P.test_P1_interrupted_continuation_orphan`로 실행합니다. Q9와 P1을 봅니다.
- 이전 재현 스크립트 일곱 개(`repro.py`, `repro2.py`, `recheck.py`, `recheck2.py`, `probe3.py`, `probe4.py`, `probe5.py`)의 결과는 그대로 유지해야 합니다.
- 재현 스크립트는 수정하지 말고 진단용으로만 쓰세요.
- 작업 경계는 이전과 같습니다.
  - 설계 문서와 `docs/proposals/`는 읽기만 합니다.
  - commit, push, 실제 Orca Run, 다른 모델 호출은 하지 마세요.
  - 기존 테스트를 삭제하거나 약하게 만들지 마세요.

## 고칠 문제

### Z1 [MAJOR] 다른 Run이 미검토 AGY 변경을 리뷰 없이 수용함

- 현재 결과:
  - **probe6r R10:** 같은 작업 폴더에서 아무것도 쓰지 않은 Run B를 먼저 만듭니다. 그 뒤 Run A가 Hydrogen으로 쓰고 release한 다음 HOLD됩니다. 이 상태에서 B를 계속 진행하면 Sol S 작성으로 처리되고, 리뷰 0건으로 수용됩니다. 수용된 diff에 A의 AGY 변경이 들어 있습니다. 별도 승인도 필요 없습니다.
  - **probe6 Q9:** HOLD된 A가 아니라 다른 Run B를 `init --continues B`로 승계해도 같은 결과가 나옵니다.
- 원인:
  - `--continues` 경로는 `_unresolved_preserved_runs` 검사를 건너뜁니다.
  - `candidate`와 `accept`는 같은 작업 폴더에 다른 미해결 Run이 있는지 확인하지 않습니다.
- 설계: "보존된 변경이 남아 있는데 승계 정보를 확인할 수 없으면 새 Run을 시작하지 않는다." 미검토 변경은 필수 검토 없이 수용하지 않습니다.
- 기대 동작:
  1. `init --continues P`도 미해결 Run 검사를 합니다. 다만 P와 P의 승계 계보(같은 최초 Run)는 검사에서 뺍니다. 다른 미해결 Run이 있으면 그 Run ID를 밝혀 HOLD합니다.
  2. `candidate`와 `accept`는 같은 작업 폴더 경로에 기록된 다른 Policy 8 Run 가운데 미해결 Run이 있으면 HOLD합니다. 미해결의 기준은 `_unresolved_preserved_runs`와 같습니다. 즉 수용·폐기·승계·정리되지 않았고, 작성자나 확정되지 않은 build 의도가 있는 Run입니다. 이때도 자신과 자신의 승계 계보는 뺍니다.
  3. "작업 폴더당 활성 Run 하나" 같은 새 규칙은 추가하지 마세요. 쓰기 없는 Run이 함께 있는 것은 지금처럼 허용합니다.

### Z2 [MINOR] Ctrl-C로 init이 중단되면 되돌리기가 실행되지 않음

- 위치: `cmd_init`의 되돌리기 처리(835행 부근 `except Exception as orig_exc`)
- 현재 결과(probe6 P1): KeyboardInterrupt가 되돌리기 없이 전파됩니다. 그래서 `creating` 상태의 고아 색인 항목이 남고, 승계를 다시 시도해 성공한 뒤에도 일반 init이 계속 HOLD됩니다.
- 기대 동작:
  - 되돌리기는 `BaseException`에서도 실행하고, 원래 예외를 다시 던집니다.
  - KeyboardInterrupt와 SystemExit 뒤에는 부모 Run이 바뀌지 않고, 자식 증거와 `creating` 항목이 남지 않아야 합니다.
  - 다른 위치의 `except Exception`은 바꾸지 마세요.

## 문서 (코드 변경 없음)

`references/conductor.md`에 다음을 짧게 적으세요.

- **운용 규칙:**
  - 작업 폴더 하나에는 한 번에 Run 하나만 진행합니다.
  - 승계는 HOLD 메시지에 적힌 Run만 합니다.
- **탈출 절차:**
  - **미해결 변경이 남은 채 저장소 폴더를 옮긴 경우:** 저장소를 원래 위치로 되돌린 뒤 승계하거나 폐기합니다. `index-resolve`는 마지막 수단이며, "보존 변경을 확인할 수 없음"이 기록된다는 점도 적습니다.
  - **내용이 빈 잠금 파일:** flow 프로세스가 실행 중이 아닌지 확인한 뒤 수동으로 지웁니다.
  - **SIGKILL 등으로 `creating` 항목이 남은 경우:** `git stash -u`로 작업 폴더를 기준 tree로 되돌립니다. 그다음 `index-resolve`로 항목을 정리하고 `git stash pop`으로 변경을 복원합니다.

`CHANGELOG.md`에도 Z1과 Z2를 적으세요.

## 테스트

Z1과 Z2마다 `tests/test_policy8.py`에 회귀 테스트를 추가하세요. 수정 전에 실패하는 것을 먼저 확인하세요.

- **Z1:**
  - 먼저 만든 쓰기 없는 Run이 다른 Run의 미해결 AGY 변경 뒤에 `candidate`나 `accept`에서 HOLD함
  - 다른 Run을 잘못 승계하려 하면 init이 HOLD함
  - 올바른 Run(HOLD 메시지에 적힌 Run)의 승계는 계속 성공함
  - 다른 작업 폴더의 미해결 Run은 `candidate`와 `accept`를 막지 않음. 그 작업 폴더의 init 차단은 지금처럼 유지됨
- **Z2:** init 중 KeyboardInterrupt 뒤 부모가 그대로이고 `creating` 항목이 없으며, 승계 재시도 뒤 일반 init 판정이 정상임

## 완료 기준

- **probe6r R10:** 진행이 HOLD로 멈추고 `accepted: True`가 나오지 않습니다.
- **probe6 Q9:** 잘못된 승계 init이 HOLD됩니다. 스크립트가 예외로 멈추는 것이 기대 결과입니다.
- **probe6 P1:** `creating` 고아 항목이 남지 않습니다.
- **이전 재현 스크립트 일곱 개:** 지금과 같은 결과입니다.
- `python3 -B -m unittest discover -s tests -v`가 전부 통과합니다. 현재 112개입니다.
- `git diff --check`가 통과합니다.

## 마지막 보고

한국어로 짧게 다음을 적으세요.

- Z1과 Z2의 수정 내용과 추가한 테스트 이름
- probe6와 probe6r의 수정 후 출력
- 실행한 명령과 결과

실행하지 않은 검사를 통과했다고 쓰지 마세요.
