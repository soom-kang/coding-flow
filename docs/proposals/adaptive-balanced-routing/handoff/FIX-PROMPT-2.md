Coding Flow Policy 8의 1차 수정분을 독립 재검토한 결과, 아직 해결되지 않은 문제가 3건 남았습니다. 모두 재현했습니다. 이 3건과 아래 정리 항목만 고치세요. 이미 해결된 F2~F6, S2, S3의 동작은 바꾸지 마세요.

> 이전 버전 기록입니다. [현재 사용법](../../../../README.ko.md) · [자료 목록](../../../archive.md)

## 기준과 재현

- 설계 기준: `docs/superpowers/specs/2026-12-17-adaptive-balanced-routing-design.md`
- 재현 스크립트: `docs/proposals/adaptive-balanced-routing/handoff/repro/` 폴더의 `recheck.py`, `recheck2.py`. 저장소 루트에서 `python3 -B <경로>`로 실행합니다.
  - `recheck.py`에서 봐야 할 시나리오는 B, C, F입니다. D와 E는 현재 동작 확인용이고 A는 무시하세요.
  - `recheck2.py`에서 봐야 할 시나리오는 A2입니다. G는 정상 동작 확인용입니다.
- 1차 재현 스크립트 `repro.py`, `repro2.py`는 지금 모두 HOLD나 거절로 멈춥니다. 수정 후에도 그대로여야 합니다.
- 재현 스크립트는 수정하지 말고 진단용으로만 쓰세요.
- 작업 경계는 이전과 같습니다.
  - 설계 문서와 `docs/proposals/`는 읽기만 합니다.
  - commit, push, 실제 Orca Run, 다른 모델 호출은 하지 마세요.
  - 기존 테스트를 삭제하거나 약하게 만들지 마세요.

## 고칠 문제

### N1 [높음] 복구를 한 번 쓴 작업은 이후 수정과 재검토가 모두 막힘

1차 수정에서 새로 생긴 결함입니다.

- 위치: `flow.py`의 `cmd_decide` 복구 계산. 아직 처리하지 않은 거절이 없는 `else` 분기(1073행 부근)입니다.
- 현재 결과:
  - 작성 경로(recheck2 A2): Astra 거절 → Sol이 복구 작성 → 검토 FAIL → `fix` → 수정용 `decide build`가 `HOLD: recovery exhausted for logical task`로 멈춥니다.
  - 검토 경로(recheck B): Neon 거절 → Sonnet이 복구 검토에서 FAIL → 수정 후 재동결 → 재검토 `decide`도 같은 HOLD로 멈춥니다.
- 설계:
  - "복구는 실행한 Dispatch가 거절된 뒤 다른 후보를 시작하는 것을 뜻한다."
  - "필수 검토 종료 확인 후 같은 작성 Dispatch로 두 번까지 수정하고 재분류와 재동결을 거쳐 재검토한다."
- 기대 동작:
  - 복구 예산은 새로운 거절 뒤 다른 후보를 시작할 때만 씁니다.
  - 복구로 시작한 작성자에게 보내는 수정은 수정 횟수로만 셉니다.
  - 수정 뒤 재검토는 같은 검토자를 다시 쓰고, 이것도 복구로 세지 않습니다.
  - 그 재검토자가 다시 거절되면 그때 복구 예산이 남았는지 판정합니다. 이미 썼다면 HOLD합니다.

### N2 [중간] 별도 증거 폴더를 쓰면 다른 작업 폴더에서 승계 없이 새 Run을 만들 수 있음

F1의 남은 경로입니다.

- 위치: `_runs_root`(57행 부근), `_unresolved_preserved_runs`(243행 부근), `cmd_init`
- 현재 결과(recheck F): `CODING_FLOW_EVIDENCE_ROOT`를 쓰면 같은 저장소에서는 막힙니다. 하지만 `git worktree add`로 만든 다른 폴더에서는 Hydrogen 변경을 커밋한 뒤 `--continues` 없이 `init`이 exit 0으로 성공합니다. 저장 위치가 `digest([repo, common])`, 즉 작업 폴더마다 달라지기 때문입니다.
- 설계: "변경을 커밋하거나 작업 폴더를 바꿔도 같은 규칙을 적용한다."
- 기대 동작:
  - 미해결 Run 검사는 같은 Git common directory를 쓰는 모든 작업 폴더의 Policy 8 Run을 봅니다. 기본 저장소와 별도 증거 폴더 모두 마찬가지입니다.
  - Run을 만들 때 common directory를 기록하고, 검사는 그 값을 기준으로 합니다.
  - 기존 저장 위치와 `load_run`의 경로 검증은 유지합니다.
  - Policy 7 Run과 다른 저장소의 Run은 이 검사 대상이 아닙니다.
  - 미해결 Run의 저장소 경로가 사라졌거나 상태를 확인할 수 없으면 건너뛰지 말고 HOLD합니다.

### N3 [중간] 시작 기록을 미실행으로 정리할 때 원래 요청과 대조하지 않음

S1입니다.

- 위치: `cmd_observe`의 `settle_intent`(1965행 부근)
- 현재 결과(recheck C): 한 번도 기록되지 않은 `request="never-seen-req"`로도 미실행 확정이 통과합니다. decide 기록에는 원래 요청 ID가 없어서 대조할 대상이 없습니다.
- 설계: "Dispatch 확인, 거절 확인, 미실행 확인 중 하나로 확정될 때까지 같은 논리 Task의 새 시작을 막는다. 재시작 시 확정되지 않은 의도부터 Orca와 대조하고, 대조할 수 없으면 HOLD한다."
- 기대 동작:
  - `worker-start`를 보낼 때 그 요청 ID를 해당 decision에 기록하는 관찰 단계를 둡니다.
  - 요청 ID가 기록된 decision은 같은 요청 ID와 대조 결과로만 미실행 확정할 수 있습니다.
  - 요청 ID가 없는 decision은 요청을 보내기 전 중단된 경우(`not_sent_before_request`)로만 확정할 수 있습니다.
  - 다른 decision의 요청 ID나 기록되지 않은 요청 ID는 거절합니다.
  - `uncertain`으로 기록된 요청이 있으면, 그 요청과 연결된 decision은 `settle`을 마친 뒤에만 정리할 수 있게 합니다.
  - `references/conductor.md`의 시작 절차와 복구 절차에 이 순서를 반영하세요.

## 정책 판단 (그대로 따르세요)

1. **아직 쓰지 않은 활성 작성자:** 다른 작업 폴더의 Run에 아직 아무것도 쓰지 않은 활성 작성자만 있어도 새 Run을 막는 현재 동작은 유지합니다(recheck E). 활성 작성자는 쓰지 않았다는 것이 확인되지 않았으므로 보존 대상으로 봅니다. 종료가 확인됐고 쓰지 않았음이 확인된 작성자만 제외합니다. 이 판단을 `conductor.md`에 한 줄로 적으세요.
2. **손상된 Run 파일:** 같은 저장소의 Policy 8 Run 파일을 읽을 수 없거나, 판정 중 예외가 나면 건너뛰지 말고 그 Run ID나 경로를 밝혀 HOLD합니다.

## 정리 항목

- `test_fallback_and_identity`가 절약 구성으로 바뀌어 원래 시나리오를 검사하지 않습니다. 기본 구성의 원래 시나리오를 되살리고, 절약 구성은 별도 테스트로 분리하세요.
- 잘못된 fingerprint와 겹치는 child 범위는 이제 `decide`에서 먼저 거절되어 `begin`의 같은 검사를 거치지 않습니다. 이미 만들어진 decision으로 `start`를 호출하는 테스트를 추가해 `begin`의 검사를 직접 확인하세요.

## 테스트

- N1~N3과 정책 판단 2건마다 `tests/test_policy8.py`에 회귀 테스트를 추가하세요. 수정 전에 실패하는 것을 먼저 확인하세요.
- N1은 다음을 모두 검사합니다.
  - 복구 작성자의 수정 두 번
  - 복구 검토자의 재검토
  - 수정 뒤 재검토자가 다시 거절되면 HOLD
  - 수정 세 번째는 HOLD
- N2는 별도 증거 폴더에서 다른 작업 폴더의 init 거절, 커밋 후 거절, 폐기 확인 후 허용을 검사합니다.
- N3은 기록되지 않은 요청 ID, 다른 decision의 요청 ID, 요청 ID 없이 `no_dispatch_created`를 쓰는 경우를 거절하고, 정상 경로는 허용하는지 검사합니다.

## 완료 기준

- recheck2 A2와 recheck B: 수정과 재검토의 `decide`가 성공합니다.
- recheck C: 정리가 거절됩니다.
- recheck F: 다른 작업 폴더의 init이 exit 2로 거절됩니다.
- recheck D의 정상 수용 Run은 여전히 이후 Run을 막지 않습니다. G의 겹치지 않는 병렬 작업도 여전히 허용됩니다.
- `repro.py`, `repro2.py`는 전과 같이 모두 HOLD나 거절로 멈춥니다.
- `python3 -B -m unittest discover -s tests -v`가 전부 통과합니다. 현재 95개입니다.
- `git diff --check`가 통과합니다.
- `CHANGELOG.md`와 `references/conductor.md`에 바뀐 동작을 반영합니다.

## 마지막 보고

한국어로 다음을 적으세요.

- N1~N3, 정책 판단 2건, 정리 항목 각각의 원인, 수정 내용, 추가한 테스트 이름
- 재현 스크립트 네 개의 수정 후 출력
- 실행한 명령과 결과
- 남은 한계

실행하지 않은 검사를 통과했다고 쓰지 마세요.
