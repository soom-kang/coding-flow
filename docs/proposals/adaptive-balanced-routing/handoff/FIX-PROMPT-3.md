Coding Flow Policy 8의 2차 수정분을 독립 재검토한 결과, 새 결함 2건과 저장소 판별 공백 2건, 테스트 공백 1건이 남았습니다. 이 다섯 가지만 고치세요. N1~N3, 정책 판단 2건, 1차 결함 F1~F6의 해결 동작은 바꾸지 마세요.

> 이전 버전 기록입니다. [현재 사용법](../../../../README.ko.md) · [자료 목록](../../../archive.md)

## 기준과 재현

- 설계 기준: `docs/superpowers/specs/2026-12-17-adaptive-balanced-routing-design.md`
- 재현 스크립트: `docs/proposals/adaptive-balanced-routing/handoff/repro/probe3.py`. 저장소 루트에서 `python3 -B <경로>`로 실행합니다.
  - 볼 시나리오는 T1, T2, T3, T4b입니다.
  - T4a와 T5는 현재 올바른 동작을 확인하는 용도입니다.
  - T6은 고치지 않습니다. 릴리스 전 개발 중에 만든 Run에만 해당합니다.
- 이전 재현 스크립트 `repro.py`, `repro2.py`, `recheck.py`, `recheck2.py`는 지금 결과를 그대로 유지해야 합니다. `recheck.py` A의 KeyError는 스크립트 문제이므로 무시하세요.
- 재현 스크립트는 수정하지 말고 진단용으로만 쓰세요.
- 작업 경계는 이전과 같습니다.
  - 설계 문서와 `docs/proposals/`는 읽기만 합니다.
  - commit, push, 실제 Orca Run, 다른 모델 호출은 하지 마세요.
  - 기존 테스트를 삭제하거나 약하게 만들지 마세요.

## 고칠 문제

### M1 [높음] `start`가 배정 기록의 범위와 실제 시작 범위를 대조하지 않음

- 위치: `flow.py`의 `begin`(1650행 부근), `observed()`
- 현재 결과(probe3 T1):
  1. `src/app.py`에서 Astra 작성이 거절됩니다.
  2. `src/other.py`로 decide하면 다른 논리 Task라서 Astra가 다시 배정됩니다.
  3. 그 배정 기록으로 `scope=["src/app.py"]`를 지정해 start하면 통과합니다.
  - 결과적으로 거절된 모델 제외와 범위별 복구 한도를 모두 우회합니다.
- 설계: "기존 배정은 이 기록과 실제 관측값을 대조해 검증한다."
- 기대 동작:
  - build 작성자의 시작 범위는 배정 기록의 `scope`와 같거나 그 안에 있어야 합니다. 벗어나면 거절합니다.
  - 검토와 QA는 배정 기록의 fingerprint와 일치해야 합니다.
  - 시작 뒤 `release`나 `observed()`에서 보고된 실제 변경 파일이 배정 범위를 벗어나면 그 작성자는 수용하지 않고 HOLD합니다. 기존 범위 위반 처리가 있으면 그것을 재사용하세요.

### M2 [중간] 아직 확정되지 않은 시작 의도가 다른 Run 생성을 막지 않음

- 위치: `_unresolved_preserved_runs`의 `has_writes` 판정(323행 부근)
- 현재 결과(probe3 T3): Hydrogen build 배정에 `launch_request`까지 기록하고 시작은 관측하지 않은 상태에서, 다른 작업 폴더의 `init`이 통과합니다.
- 설계: "Dispatch 확인, 거절 확인, 미실행 확인 중 하나로 확정될 때까지 같은 논리 Task의 새 시작을 막는다."
- 기대 동작:
  - 확정되지 않은 build 시작 의도는 쓰기 가능성이 있는 작성자로 봅니다. 요청 ID 기록 여부와 관계없이 그렇습니다.
  - 이런 의도가 있는 Run은 미해결 Run으로 판정합니다.
  - 미실행 확정, 거절 확인, 또는 시작 확인 뒤 기존 규칙으로 판정합니다.
  - 정책 판단 1(아직 쓰지 않은 활성 작성자 차단)과 같은 기준입니다. `conductor.md`의 해당 줄에 반영하세요.

### M3 [중간] 증거 폴더 설정을 바꾸면 미해결 Run을 찾지 못함

- 위치: `_runs_root`, `_unresolved_preserved_runs`, `cmd_init`
- 현재 결과(probe3 T2): `CODING_FLOW_EVIDENCE_ROOT` 아래 Run에 AGY 변경이 남아 있어도, 이 변수 없이 `init`하면 통과합니다. 기본 위치 검사가 별도 증거 폴더를 모르기 때문입니다.
- 설계: "변경을 커밋하거나 작업 폴더를 바꿔도 같은 규칙을 적용한다."
- 결정: 증거 폴더 설정을 바꾸는 것도 작업 폴더를 바꾸는 것과 같이 취급합니다.
- 기대 동작:
  - Git common directory 아래에 Run 색인을 둡니다(예: `<common>/coding-flow/run-index.json`). Policy 8 Run을 만들 때 Run ID, 증거 폴더 경로, 작업 폴더 경로를 원자적으로 기록합니다.
  - 미해결 Run 검사는 현재 설정과 관계없이 이 색인에 있는 모든 Run을 확인합니다.
  - 색인 파일이 손상됐거나 기록된 Run 파일을 읽을 수 없으면 HOLD합니다.
  - 색인에는 비밀값이나 개인정보를 넣지 않습니다. 경로와 Run ID만 둡니다.
  - 기존 저장 위치와 `load_run`의 경로 검증은 유지합니다.

### M4 [중간] 정리된 작업 폴더의 손상된 Run을 건너뜀

- 위치: `_unresolved_preserved_runs`
- 현재 결과(probe3 T4b): 별도 증거 폴더에서 `git worktree prune`으로 지운 작업 폴더의 Run 파일이 손상돼 있으면 건너뜁니다. 같은 상황에서 작업 폴더가 살아 있으면(T4a) HOLD합니다.
- 기대 동작: M3의 색인으로 저장소를 판별합니다. 색인에 있는 Run이면 작업 폴더가 사라졌거나 파일이 손상됐어도 Run ID와 경로를 밝혀 HOLD합니다. 정책 판단 2와 같은 기준입니다.

### M5 [낮음] `begin`의 fingerprint 불일치 분기를 실행하는 테스트가 없음

- 위치: `begin`의 `review decision fingerprint mismatch` 분기
- 기대 동작: 검토 배정을 만든 뒤 동결본이 바뀐 상황(수정 후 재동결 등)을 만들고, 이전 배정 기록으로 `start`를 호출해 이 분기의 오류 메시지를 단언하세요. 이 상황을 정상 명령으로 만들 수 없다면, 이유를 보고하고 run.json을 직접 바꾸는 테스트로 분기를 확인하세요.

## 테스트

- M1~M4마다 `tests/test_policy8.py`에 회귀 테스트를 추가하세요. 수정 전에 실패하는 것을 먼저 확인하세요.
- M1은 다음을 모두 검사합니다.
  - 배정 범위 밖 시작 거절
  - 배정 범위 안의 더 좁은 범위 시작 허용
  - 시작 뒤 범위 밖 파일 변경 시 HOLD
- M2는 다음을 검사합니다.
  - 요청 ID가 있는 미확정 의도와 없는 미확정 의도가 모두 다른 작업 폴더의 init을 막음
  - 미실행 확정 뒤에는 허용
- M3은 다음을 검사합니다.
  - 별도 증거 폴더 → 기본 위치 전환
  - 기본 위치 → 별도 증거 폴더 전환
  - 색인 손상 시 HOLD
  - 다른 저장소의 Run은 막지 않음
- M4는 작업 폴더를 정리한 뒤 손상된 Run이 있으면 HOLD하는지 검사합니다.

## 완료 기준

- probe3 T1: start가 거절됩니다.
- probe3 T2, T3, T4b: 새 `init`이 HOLD됩니다.
- probe3 T4a와 T5: 지금과 같습니다.
- `repro.py`, `repro2.py`, `recheck.py`, `recheck2.py`: 지금과 같은 결과입니다.
- `python3 -B -m unittest discover -s tests -v`가 전부 통과합니다. 현재 103개입니다.
- `git diff --check`가 통과합니다.
- `CHANGELOG.md`와 `references/conductor.md`에 바뀐 동작을 반영합니다.

## 마지막 보고

한국어로 다음을 적으세요.

- M1~M5 각각의 원인, 수정 내용, 추가한 테스트 이름
- 재현 스크립트 다섯 개의 수정 후 출력
- 실행한 명령과 결과
- 남은 한계

실행하지 않은 검사를 통과했다고 쓰지 마세요.
