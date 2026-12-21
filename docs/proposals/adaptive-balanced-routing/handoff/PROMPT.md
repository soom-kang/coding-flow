이 저장소의 Coding Flow를 Policy 7에서 Policy 8로 구현하세요. 설계 검토나 모델 비교 실험은 하지 말고, 구현과 테스트를 끝까지 진행하세요.

> 이전 버전 기록입니다. [현재 사용법](../../../../README.ko.md) · [자료 목록](../../../archive.md)

## 먼저 읽을 파일

1. `docs/superpowers/specs/2026-12-17-adaptive-balanced-routing-design.md` (규칙의 기준. 이 프롬프트와 다르면 작업을 멈추고 차이를 알리세요.)
2. `skills/coding-flow/workflow.yaml`, `skills/coding-flow/scripts/flow.py`, `tests/test_flow.py`
3. `skills/coding-flow/SKILL.md`, `skills/coding-flow/references/*.md`
4. `docs/validation.md`에서 테스트와 패키징 관련 부분만

## 작업 경계

- 수정 가능: `skills/coding-flow/`, `tests/`, `README.md`, `README.ko.md`, `CHANGELOG.md`, `docs/validation.md`, `docs/assets/`의 배정 도식
- 설계 문서와 `docs/proposals/`는 읽기만 하세요. 이미 있는 미추적 파일을 지우거나 덮어쓰지 마세요.
- commit, push, tag, release, 전역 설치, 실제 Orca Run, 다른 모델 호출, 하위 에이전트 실행은 하지 마세요.
- `.env`, 키, 인증서 등 비밀값 파일을 열지 마세요. 새 외부 의존성을 추가하지 마세요.
- 기존 함수와 상태 파일을 확장하세요. 별도 서비스나 스케줄러를 만들지 마세요.
- 기존 테스트의 기대값은 Policy 8에서 의도적으로 바뀐 배정과 버전에 한해 고치세요. 테스트를 삭제하거나 건너뛰거나 검증을 약하게 만들지 마세요.

## 확정된 배정

| 등급 | 기본 작성 | 절약 구성 작성 | 필수 검토 |
|---|---|---|---|
| S | gpt-6.2-sol medium | gemini-4-hydrogen high | 기존 검사. Hydrogen 작성 시 claude-sonnet-5-5 high 추가 |
| M | gpt-6.3-astra medium | gpt-6.2-sol high | gemini-4-neon high |
| L | gpt-6.3-astra high | gpt-6.2-sol xhigh | gemini-4-neon high |
| M/L UI 변경 | 등급별 작성자 | 등급별 작성자 | claude-sonnet-5-5 high와 Playwright QA |
| Critical | gpt-6.3-astra xhigh | 적용하지 않음 | claude-sonnet-5-5 high(UI QA 포함)와 claude-opus-5-5 high |

대체 순서는 설계의 "한도와 복구" 표를 그대로 따르세요. Orca에서 AGY의 agent ID는 `antigravity`이고 모델과 effort를 따로 지정합니다(`--agent antigravity --model gemini-4-neon --effort high`). `gemini-4-neon-high` 같은 AGY CLI 전용 ID를 배정에 쓰지 마세요.

## 구현 순서

각 단계에서 실패하는 테스트를 먼저 추가하고, 통과를 확인한 뒤 다음 단계로 가세요.

1. **정책과 설정:** policy 8, 패키지 버전 4.2.0으로 올립니다. Policy 7 Run은 자동 변환하지 않고 v4.1.0으로 마치도록 HOLD 안내를 냅니다. `init`에 `--profile standard|economy`(기본 standard)와 `--agy-approval <승인 ID>`를 추가하고 둘 다 binding에 고정합니다. AGY 승인이 없으면 AGY 후보를 제외합니다.
2. **후보 산출:** `route`를 읽기 전용으로 유지하면서 후보 순서, 선택, 제외 사유를 반환하게 합니다. 작성자와 필수 검토자를 한 쌍으로 확인합니다. effort가 달라도 같은 모델은 자기 변경을 검토할 수 없습니다. AGY 작성 이력이 있으면 Gemini 검토와 선택 지원을 제외합니다. Hydrogen 배정 전에는 예상 파일을 `needs_review`의 경로·개수 조건으로 검사하고, 해당하거나 파일을 특정할 수 없으면 M으로 올립니다.
3. **한도 상태:** 확인된 한도를 모델, 공유 pool, 공급사 범위로 기록하고 새 증거로만 해제합니다. Codex 공유 한도와 범위 불명 Codex 한도는 Run HOLD입니다. 일반 429와 통신 단절은 한도로 처리하지 않습니다.
4. **결정과 시작 의도:** worker-start 전에 decision_id, 후보와 제외 사유, 선택 모델과 effort, 시작 의도를 한 번에 저장합니다. `start` 관찰은 그 decision_id와 대조합니다. 이후 한도가 바뀌어도 `observed`와 `decision`이 이미 시작한 배정을 현재 후보로 다시 판정하지 않게 하세요. 미확정 의도가 있으면 같은 논리 Task의 새 시작을 막습니다. AGY의 `start`에는 자료 전달 전에 실제 모델을 확인했다는 증거 ID를 요구합니다.
5. **누적 작성 이력과 리뷰:** 현재 epoch만 보지 말고 원래 기준 tree 이후 실제로 쓴 모든 작성자로 필수 리뷰와 제외 모델을 계산합니다. 쓰지 않았음이 확인된 작업자만 뺍니다. AGY가 작성한 S는 검사와 독립 리뷰가 모두 있어야 수용합니다.
6. **복구와 승계:** 복구는 논리 Task당 한 번이며 사전 제외는 세지 않습니다. 부분 쓰기는 보존하고 HOLD합니다. 새 Run은 `init --continues <run>`과 사용자 승인 ID로만 이어받고, 최초 Run ID, 원래 기준 tree, 작성자, 복구·수정 횟수, 미해결 결함을 승계합니다. snapshot 객체는 Run별 `evidence_dir/objects`에 있으므로 새 Run에서도 원래 tree를 읽을 수 있게 하세요. 보존된 변경이 있는데 `--continues`가 없으면 커밋 여부와 관계없이 새 Run을 막습니다.
7. **선택 지원:** 원인 불명이고 로컬 검색으로 좁히지 못한 M/L에만 Hydrogen 탐색을 작성 전에 한 번 허용합니다. UI 변경에는 Terra 캡처를 우선합니다. 결과는 수용권이 없고, 조율자가 재현해 `confirm_finding`으로 기록한 결함만 FAIL로 바꿉니다. 늦은 보고는 수용을 막지 않습니다.
8. **문서:** SKILL, conductor, packets, review-qa, legacy, metrics, README 두 개, CHANGELOG, validation과 바뀐 배정 도식을 새 동작에 맞춥니다. Neon의 리뷰 품질과 절감 효과는 측정하지 않았다고 적고 효과를 주장하지 마세요.

기존 inline, parallel_review, delta_review는 기본 OFF를 유지하고 절약 구성이나 AGY 작성과 함께 켜면 거절하세요. 동시 작업자 3명, 수정 2회, 금지 effort 규칙을 유지하세요.

## 완료 기준

- 설계의 회귀 사례 표에 있는 모든 행을 이름으로 찾을 수 있는 자동 테스트로 추가합니다.
- 정상 배정은 S/M/L/Critical, UI 유무, 두 구성, AGY 승인 유무를 조합해 검사합니다.
- Policy 7 Run 거절, 중복 이벤트, 시작 응답 유실, Critical 리뷰 누락, 승계 정보 누락을 검사합니다.
- `python3 -B -m unittest discover -s tests -v`가 전부 통과해야 합니다. 수정 전 기준은 49개 통과, 약 60초입니다. 시작 전에 한 번 실행해 기준을 확인하세요.
- `git diff --check`가 통과해야 합니다.
- `scripts/package.py`는 HEAD만 묶으므로 실행하지 마세요. 대신 임시 폴더에서 `write_archive`에 현재 작업 파일을 넘겨 압축을 풀고 `flow.py --help`와 문서의 상대 링크를 확인하세요.

## 멈출 때

설계와 코드가 충돌해 사용자 결정이 필요하면 추측하지 말고 해당 위치, 선택지, 영향을 적고 멈추세요. 그 밖의 구현 세부 사항은 기존 방식에 맞춰 정하고 계속하세요. 같은 원인으로 두 번 실패하면 테스트를 약하게 만들지 말고 원인을 보고하세요.

## 마지막 보고

한국어로 변경 파일, 단계별 구현 내용, 실행한 명령과 결과, 설계의 회귀 사례와 테스트 이름의 대응표, 직접 정한 사항, 확인하지 못한 사항을 적으세요. 실제로 실행하지 않은 검사를 통과했다고 쓰지 마세요.
