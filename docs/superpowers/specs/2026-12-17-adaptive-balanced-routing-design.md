# Coding Flow · Adaptive Balanced Routing

> 이전 버전 기록입니다. [현재 사용법](../../../README.ko.md) · [자료 목록](../../archive.md)

2026-12-17 KST 설계 · 2026-12-18 v4.2.0 구현(d7f3b9b) · Policy 8 · B 균형형 · 기준 77c2ff6, v4.1.0 Policy 7 · 독립 검토와 모델 최적화 반영 개정

작동 구조는 [아키텍처 다이어그램](../../proposals/adaptive-balanced-routing/architecture.html)을 참고한다. 규칙이 다르면 이 문서가 우선한다.

## 목적과 대안

완료된 요청 하나에 드는 토큰, 시간, 공급사별 한도를 함께 줄이면서 필수 검토를 유지한다. 구현은 Codex, 일반 독립 검토는 AGY, UI QA와 Critical 검토는 Claude가 맡는다. AGY를 Sol 장애 때만 쓰는 안은 Codex 공유 한도가 끝나면 조율자도 멈추므로 효과가 작아 제외했다. 자동 학습 라우팅은 비교 자료가 부족해 쓰지 않고 사전 승인된 역할 표만 사용한다. 모델 선택 근거와 수치는 [최적화 제안](../../proposals/adaptive-balanced-routing/OPTIMIZATION.md)에 있다. 공개 벤치마크는 후보 선정에만 쓰며 이 흐름의 절감 효과로 보지 않는다. 현재 기준은 [workflow.yaml](https://github.com/soom-kang/coding-flow/blob/d7f3b9b7191cf114de5d476be79b8441fbc75c11/skills/coding-flow/workflow.yaml), [flow.py](https://github.com/soom-kang/coding-flow/blob/d7f3b9b7191cf114de5d476be79b8441fbc75c11/skills/coding-flow/scripts/flow.py), [검토 계약](https://github.com/soom-kang/coding-flow/blob/d7f3b9b7191cf114de5d476be79b8441fbc75c11/skills/coding-flow/references/review-qa.md)이다.

## 기본 배정표

Astra 6.3 high(기존 xhigh 허용)가 Run을 소유한다. 조율자 한도 도달 시 신규 배정을 멈추고 같은 소유자가 복구할 때까지 HOLD한다. 기존 Run은 기존 버전을 따른다. 아래는 Policy 8 새 Run의 배정이다. AGY 전송 승인이 없는 Run은 AGY 역할을 제외하고 아래 대체 순서를 쓴다. Standard와 위임이 기본이며 기존 실험과 혼용하지 않는다. S/M/L 판정은 기존 requirements를 유지하고 Critical은 보호된 L이다. 등급 하향 금지.

| 등급 | 구현 | 필수 검토 | 선택 지원 |
|---|---|---|---|
| S | Sol 6.2 medium | 기존 검사만 | 없음 |
| M | Astra 6.3 medium | Neon high | 원인 불명 시 Hydrogen high 탐색 |
| M, UI 변경 | Astra 6.3 medium | Sonnet 5.5 high와 QA | Terra 6.1 medium 캡처 |
| L | Astra 6.3 high | Neon high | 원인 불명 시 Hydrogen high 탐색 |
| L, UI 변경 | Astra 6.3 high | Sonnet 5.5 high와 QA | Terra 6.1 high 캡처 |
| Critical | Astra 6.3 xhigh | Sonnet 5.5 high 및 Opus 5.5 high | 없음 |

- L과 Critical에서 design_unclear일 때만 구현 전 Opus 5.5 high가 결정안을 낸다. Critical에서 Opus가 불가하면 설계를 대체하지 않고 새 호출 없이 HOLD한다. Critical의 설계자와 Opus 검토자는 다른 세션이다.
- UI 변경은 Playwright QA 필수이며 필수 검토자가 같은 세션에서 수행한다. Critical의 UI 변경은 Sonnet 검토자가 QA를 맡는다. AGY 검토자는 동결 자료만 받으므로 UI 변경의 필수 검토에서 제외한다. Terra는 캡처 보조만 한다.
- Hydrogen 탐색은 unknown_cause이고 로컬 검색만으로 관련 파일을 좁히지 못한 M/L에서 구현 전에 한 번만 쓴다. 읽기 전용이며 결과는 작성자에게만 전달하고 검토자에게는 주지 않는다. 탐색자 종료를 확인한 뒤 작성자를 시작한다. Critical에는 쓰지 않는다.
- 선택 지원은 한 건만 고르고 UI 캡처를 탐색보다 우선한다. 미승인 또는 불가 시 생략한다.
- Carbon, Argon, AGY Orchestrator, AGY 경유 Claude, Luna, Haiku와 구세대 모델은 자동 배정하지 않는다. Fable은 사용하지 않는다. Fast와 Ultrafast는 현재 요청이 명시한 경우에만 쓴다.

## Codex 절약 구성과 AGY 작성

절약 구성은 Run을 만들 때 사용자가 선택해 고정한다. 한도를 추정해 자동으로 켜거나 Run 도중 바꾸지 않는다. 조율자가 정상일 때만 유효하며, Codex 공유 한도이거나 범위가 불명이면 Run을 HOLD한다.

| 등급 | 절약 구성의 작성자 | 필수 검토 | 검토 대체 |
|---|---|---|---|
| S | Gemini 4 Hydrogen high | Sonnet 5.5 high와 기존 검사 | fresh Astra 6.3 high |
| M | Sol 6.2 high | 기본 배정표와 같음 | 아래 대체 표 |
| L | Sol 6.2 xhigh | 기본 배정표와 같음 | 아래 대체 표 |
| Critical | 적용하지 않음 | 기본 배정표와 같음 | 없음 |

- **S도 AGY 작성이면 기존 검사와 독립 리뷰가 모두 필수**다. 추가 검토 비용까지 포함해 비교한다. AGY 작성 이력이 있으면 모든 검토에서 AGY와 Gemini 계열을 제외하고 선택 지원을 생략한다.
- 작성자와 검토자를 한 쌍으로 계획한다. 작성 전 검토자를 확보할 수 없으면 다음 적격 조합을 찾는다. 작성 후 적격 검토자가 없으면 HOLD한다. 필수 검사나 리뷰가 없으면 수용하지 않는다.
- AGY의 모든 역할은 전송 전 프로젝트·자료·목적지 승인, 회사가 허용한 계정, 모델 확인 전 저장소 접근 차단, 실제 모델 식별을 증명해야 한다. 작성에는 범위별 쓰기 격리도 필요하다. 하나라도 미확인이면 AGY를 제외한다. 구현과 탐색에는 승인된 범위와 기준만, 검토에는 동결 자료만 전달한다. UI 변경을 검토하는 Sonnet이나 Astra에는 동결본과 일치하는 승인된 앱 실행 환경도 제공한다. 신청한 모델과 실배정이 다르면 즉시 중지하고 대조한다.
- Hydrogen을 배정하기 전에 쓰기 범위와 예상 변경 파일을 기존 needs_review 조건에 대조한다. 테스트·설정 등 검토 대상 경로를 포함하거나, 파일이 3개를 넘거나, 예상 파일을 특정할 수 없으면 처음부터 M으로 분류해 M 조합을 쓴다. 이 사전 분류는 AGY 작성 후보를 산출할 때만 적용하며 기존 S 경로는 바꾸지 않는다.
- 재분류 시 기존 권한으로 계속 쓰지 않는다. Hydrogen 작성 중 M 이상이 되면 해당 Dispatch의 수정 권한을 중지한다. 변경이 있으면 보존 후 HOLD하고 아래 승계 규칙에 따른 승인된 새 계획을 요구한다. 쓰기 전이면 종료 확인 후 새 등급으로 재계획하며 복구 예산을 초기화하지 않는다. 등급은 그대로이고 위험 정보만 추가되면 쓰기를 멈추고 범위를 다시 승인받은 뒤 같은 Dispatch로 재개할 수 있다. 이때 필수 검토자도 다시 정한다. M/L/Critical에는 AGY 작성 권한을 부여하지 않는다.

## 실행 경계

1. 기존 flow route에서 등급, 역할, 실제 작성자 목록, 전송 허가, 현재 host와 계정의 catalog, 차단된 quota 범위를 읽어 후보와 제외 사유를 산출한다. flow observe에서는 저장된 decision_id의 기록과 실배정, 증거를 대조한다. 바뀐 한도 상태로 기존 배정을 다시 산출하지 않는다. 전역 자동 전환이나 별도 스케줄러는 두지 않는다.
2. Orca의 agent models와 worker-start를 사용한다. Codex는 gpt-6.3-astra, gpt-6.2-sol, gpt-6.1-terra, Claude는 claude-sonnet-5-5, claude-opus-5-5다. AGY의 Orca agent 후보는 antigravity다. 2026-12-17 Orca 1.4.312에서 확인한 모델 ID는 gemini-4-neon과 gemini-4-hydrogen이며 effort는 별도로 지정한다. gemini-4-{neon,hydrogen}-{effort}는 AGY CLI 전용 ID이므로 Orca 배정에 쓰지 않는다. 시작 후 실제 agent, model, effort, session, Dispatch를 확인하기 전 자료를 보내지 않는다. 검증 불가능한 호스트에서는 해당 경로를 닫는다. AGY 경유 Claude를 별도 모델로 세지 않는다.
3. 작업자는 동시 최대 3명, 범위별 작성자 1명이다. 필수 슬롯을 먼저 예약한다. 복수 범위는 기존 수동 통합과 목적지 검증 후 검사한다. diff, 검사, 기준을 하나의 fingerprint로 동결한다. 검토자는 작성자 전원, 탐색자, 설계자, 조율자, 다른 검토자와 session 및 Dispatch를 공유하지 않는다. 선택 지원 작업자는 승인된 최소 자료만 격리된 읽기 전용 환경에서 받는다. 다른 리뷰 의견은 제공하지 않는다.
4. 필수 검토 종료 시 추가 대기 없이 Astra가 결과를 비교한다. 미도착은 미측정으로 기록하고 종료를 요청한다. 실행 중인 작업자는 종료 확인까지 슬롯을 차지한다. 선택 지원은 수용권이 없고 늦은 보고는 후속 검토로 분리한다. 동결 후 선택 지원의 의견은 Astra가 동결본에서 재현하고 confirm_finding 이벤트로 기록한 경우에만 필수 검토의 판정과 관계없이 candidate를 FAIL로 바꾼다. 이후 기존 수정 경로와 수정 2회 한도를 따른다. 재현하지 못한 의견은 기록만 하고 수용을 막지 않는다. 필수 검토 종료 확인 후 같은 작성 Dispatch로 두 번까지 수정하고 재분류와 재동결을 거쳐 재검토한다. 재검토는 전체가 기본이다. 기존 delta_review 옵션을 켠 일반 M/L에서는 같은 검토 세션에 변경분과 이전 지적만 보낸다. 범위, 계약, 검사, 보안 조건, 실행 환경 또는 검토자가 바뀌거나 Critical이면 전체를 검토한다. 동일 실패 반복, 원래 작성자 상실 또는 증거 불일치는 HOLD다.

## 한도와 복구

아래는 후보 우선순위다. 연쇄 호출을 뜻하지 않는다. AGY 후보는 해당 Run의 전송 승인이 있을 때만 포함한다.

| 역할 | 기본 | 대체 후보 순서 | 실패 시 |
|---|---|---|---|
| S 구현 | Sol medium | Astra medium | HOLD |
| S 구현, 절약 구성 | Hydrogen high | Sol medium, Astra medium | HOLD |
| M 구현 | Astra medium | Sol high | HOLD |
| M 구현, 절약 구성 | Sol high | Astra medium | HOLD |
| L 구현 | Astra high | Sol xhigh | HOLD |
| L 구현, 절약 구성 | Sol xhigh | Astra high | HOLD |
| 일반 M/L 검토 (UI 변경 없음) | Neon high | Sonnet high, fresh Astra high | HOLD |
| 일반 M/L 검토 (UI 변경) | Sonnet high | fresh Astra high | HOLD |
| AGY 작성 S 검토 | Sonnet high | fresh Astra high | HOLD |
| L 설계 | Opus high | fresh Astra high | HOLD |
| Critical 설계 | Opus high | 없음 | HOLD |
| Critical 구현과 두 검토 | 지정 모델 고정 | 없음 | HOLD |
| 탐색과 캡처 | 표의 단일 모델 | 없음 | SKIP |

- 구현 전 필수 검토 후보도 확보한다. effort가 달라도 같은 모델이면 작성과 검토를 함께 맡을 수 없다. 따라서 Astra가 쓴 변경은 fresh Astra가 검토하지 않는다. Sonnet이 불가한 UI 변경은 작성 전에 Sol 작성과 fresh Astra 검토의 조합으로 바꾸고, Astra가 이미 썼다면 HOLD한다. UI 변경이 없고 Neon과 Sonnet이 모두 불가할 때도 같은 규칙을 따른다. 같은 공급사 내 다른 모델은 독립성 감소를 명시한다. Astra 검토는 조율자와 분리한다. Opus 차단이 확인되면 Critical은 구현 전에 멈춘다.
- usage_limit_reached, spend_limit_reached, model_unavailable의 확인된 범위만 차단한다. 조율자까지 차단되면 다른 후보보다 Run HOLD가 우선이다. 모델 한도는 해당 모델 전체 effort, 공유 한도는 해당 pool 전체, 범위 불명인 명시적 한도는 해당 공급사 전체를 보수적으로 제외한다. 범위 불명인 Codex 한도는 조율자도 차단된 것으로 보아, 조율자가 아직 응답하더라도 Run을 HOLD한다. 전역 예산 소진은 HOLD다. 계정 변경이나 결제 제한 우회 금지. reset_at 이후 또는 새 가용성 증거로 재확인한 뒤 해제한다. 시간 추정이나 반복 polling은 없다.
- 사전 차단은 실행 없이 건너뛴다. 실행 후 거절은 denied_dispatch와 종료 증거를 요구한다. 논리 Task당 복구는 한 번만 허용한다. 복구는 실행한 Dispatch가 거절된 뒤 다른 후보를 시작하는 것을 뜻한다. 실행하지 않은 사전 제외는 횟수에 넣지 않는다. 복구로 시작한 후보까지 거절되면 HOLD한다. 예를 들어 절약 구성에서 Hydrogen이 쓰기 전에 거절되면 Sol을 한 번 시작할 수 있고, Sol까지 거절되면 HOLD한다. Hydrogen이 사전 제외되어 Sol부터 실행했다면 Sol의 거절 뒤 Astra를 한 번 시작할 수 있다. 단순 429, 통신 단절, 미확인 응답은 request-show와 worker-show로 원 요청부터 대조한다. 상태 불명은 재발사 금지다. 정책 거절은 우회하지 않는다. transfer_denied는 전송 전 별도 승인된 목적지로만 재계획한다.
- 부분 쓰기 뒤의 재개는 아래 승계 규칙을 따른다. 구현 대체는 쓰기 전, 원 작업 종료와 기준 tree 불변 및 미작성 확인 시에만 허용한다. 부분 변경은 보존하고 HOLD한다. 다른 공급사로 대화 전체를 넘기지 않는다. 검토 대체는 동일 fingerprint로 새 세션에서 처음부터 한다. 재개 시 소유자, 버전, workspace, Dispatch, fingerprint를 재확인한다.

## 결정 기록과 이력 승계

별도 서비스를 두지 않고 기존 Run 상태에 아래 기록을 추가한다.

- **결정 고정:** 배정마다 decision_id를 만들고 당시의 등급, 후보와 제외 사유, 한도 범위, 승인, QA 가능 여부, 선택한 모델과 effort를 저장한다. 기존 배정은 이 기록과 실제 관측값을 대조해 검증한다. 이후 한도가 생기거나 풀려도 이미 시작한 배정을 다시 판정하지 않는다. 최신 상태는 새 배정에만 사용한다. 승인 철회, 모델 불일치, fingerprint 변경은 고정 기록과 관계없이 중지 사유다.
- **시작 의도:** worker-start를 호출하기 전에 decision_id와 시작 의도를 저장한다. Dispatch 확인, 거절 확인, 미실행 확인 중 하나로 확정될 때까지 같은 논리 Task의 새 시작을 막는다. 재시작 시 확정되지 않은 의도부터 Orca와 대조하고, 대조할 수 없으면 HOLD한다.
- **누적 작성 이력:** 원래 기준 tree 이후 실제로 변경한 작성자를 모든 epoch에 걸쳐 누적한다. 필수 리뷰와 검토 제외 모델은 현재 epoch가 아니라 이 이력으로 계산한다. 쓰지 않고 종료가 확인된 작업자는 넣지 않는다.
- **새 Run 승계:** HOLD된 변경을 이어받는 새 Run은 원래 Run ID, 원래 기준 tree, 누적 작성자, 복구와 수정 횟수, 미해결 결함을 승계한다. 검토 diff는 원래 기준 tree부터 만든다. 보존된 변경이 남아 있는데 승계 정보를 확인할 수 없으면 새 Run을 시작하지 않는다. 변경을 커밋하거나 작업 폴더를 바꿔도 같은 규칙을 적용한다. 승계에는 사용자 승인이 필요하며, 사용자가 변경을 폐기하면 기준 tree 복원을 확인한 뒤 승계 없이 시작할 수 있다.

## 적용과 검증

사용자 결정에 따라 별도의 모델 비교 실험은 하지 않는다. fixture와 전체 회귀 검사를 통과하면 Policy 8 새 Run에 위 배정을 적용한다. AGY 역할은 Run을 만들 때 사용자가 그 Run의 자료 전송을 승인한 경우에만 후보가 된다. 승인이 없으면 자동으로 Codex와 Claude 후보를 쓴다.

Neon의 리뷰 품질과 이 배정의 절감 효과는 측정하지 않은 채 적용한다. 문서와 변경 기록에 이 사실을 적고 효과를 주장하지 않는다. 실제 Run에서 추가 유효 결함, 놓친 결함, 오탐, 전체 대기 시간, 재작업, 관측 가능한 사용량을 기존 지표로 기록한다. 미측정을 0으로 처리하지 않는다. 필수 결함 누락이나 권한·격리 위반이 확인되면 새 Run의 AGY 전송 승인을 중단하고 사용자에게 알린다. 되돌릴 때는 신규 Run만 Policy 7 패키지로 돌리고 진행 중 Run은 시작한 버전으로 마친다.

기존 이벤트에 decision_id, parent_run, origin_tree, writers, launch_state, task, role, tier, agent, model, effort, quota_scope, reason, reset_at, denied_dispatch, recovery_count, fingerprint, outcome을 최소 기록한다. 원문과 인증 정보는 남기지 않는다. 같은 이벤트는 멱등 처리한다. 구현 시 정상 4등급, 공유 한도, 동일 모델 충돌, 응답 유실, 부분 쓰기, 재시도 소진, Critical 리뷰 누락, 승인 누락, 재시작 중복을 fixture로 검사한다. 아래 회귀 사례도 포함한다. Orca에서 모델 식별과 시작 전 자료 격리는 별도의 실환경 검증 사항이다. 현재 packet과 worktree를 지정해 시작하는 방식으로 이 순서를 지킬 수 있는지 구현 후 첫 사용 전에 확인한다. 입증하지 못하면 AGY 전송 승인을 기록하지 않고 Codex와 Claude 후보만 쓴다.

| 회귀 사례 | 기대 결과 |
|---|---|
| Hydrogen 부분 쓰기 후 새 Run에서 Sol이 다른 파일만 수정 | 원래 변경도 diff에 포함, 독립 리뷰 없이는 수용 불가 |
| Hydrogen 작성 후 Sol 차단 해제, Neon 검토 후 AGY 차단 | 기존 배정과 판정 유지 |
| UI 변경 작성 전 Sonnet 차단 | Neon을 건너뛰고 Sol 작성과 fresh Astra 검토·QA로 배정 |
| UI 변경 검토 중 Sonnet 한도 | Sol 작성분은 fresh Astra가 검토·QA, Astra 작성분은 HOLD |
| Astra 작성 M에서 Neon과 Sonnet이 작성 후 모두 불가 | HOLD |
| AGY 전송 미승인 | Neon을 제외하고 Sonnet high 검토 |
| 쓰기 범위에 테스트 경로가 있는 절약 구성 S | Hydrogen 대신 Sol high의 M 조합 배정 |
| S 작성 전 Sol 단독, Codex 공유, 범위 불명 한도 | 각각 Astra medium, HOLD, HOLD |
| 필수 검토 PASS 후 선택 지원이 보고한 결함을 재현 | FAIL로 전환, 재현하지 못한 의견은 수용을 막지 않음 |
| 시작 요청 전, 요청 후, 확인 후 각각 중단 | 논리 Task의 작성자는 최대 한 명 |
| 절약 구성 S에서 Hydrogen 거절 후 Sol도 거절 | HOLD |
| Hydrogen 사전 제외 후 Sol 거절 | Astra medium 한 번 시작 |
| Critical 설계에서 Opus 차단 | 새 호출 없이 HOLD |

## Run 고정 규칙

- 새 Run을 만들 때 단일 정책 버전, 기본 또는 절약 구성, AGY 전송 승인, 후보 순서와 설정 hash를 고정한다. route와 observe는 같은 정책 snapshot과 배정별 decision_id를 사용한다.
- 대기 중인 live Dispatch도 슬롯을 점유한다. 시작 전에 수정 가능한 작성자와 필수 검토자의 최대 동시 수를 계산한다. 필요하면 검토를 순차 실행한다. 독립 범위를 한 작성자가 순서대로 맡아도 안전한 경우에만 사전에 통합 배정한다. 그래도 3명을 초과하면 시작 전 HOLD한다. 슬롯 확보 목적으로 작성자를 종료하지 않는다.
- 논리 Task는 최초 Run ID, 역할, 고정된 범위 ID로 구분한다. 승계한 Run도 최초 Run ID를 유지한다. 전체 후보 검토는 범위 ID로 candidate를 쓴다. 대체, 재동결, 재시작, 승계는 같은 복구 예산을 공유한다. Run ID와 native event ID로 중복을 판별하고 동일 ID의 내용이 다르면 HOLD한다.

## 구현에서 더한 안전장치

v4.2.0 구현과 다섯 차례의 독립 검토에서 다음 규칙을 더했다. 세부 동작은 [조정 명령](https://github.com/soom-kang/coding-flow/blob/d7f3b9b7191cf114de5d476be79b8441fbc75c11/skills/coding-flow/references/conductor.md)을 따른다.

- **시작 범위 대조:** build 작성자의 시작 범위는 decide에서 고정한 범위 안이어야 한다. release 때 범위 밖 변경이 있으면 수용하지 않고 HOLD한다.
- **시작 요청 대조:** worker-start 요청 ID를 decision에 기록한다. 미실행 확정은 기록된 요청 ID와 Orca 대조 결과로만 한다.
- **Run 색인:** 모든 Policy 8 Run을 `<common>/coding-flow/run-index.json`에 기록한다. 미해결 작성 변경이나 확정되지 않은 build 시작 의도가 있으면 승계 없는 새 Run을 막는다. 작업 폴더, 저장소 위치, 증거 폴더 설정을 바꿔도 같다.
- **같은 작업 폴더 검사:** 다른 미해결 Run이 있으면 candidate와 accept를 HOLD한다. 승계 init도 계보 밖에 미해결 Run이 있으면 HOLD한다.
- **승계 순서:** 부모의 continued_by는 자식 Run과 색인 기록이 끝난 뒤 마지막에 쓴다. 중간에 실패하거나 중단되면 부모와 색인을 되돌린다.
- **정리 명령:** 남은 잠금은 소유 프로세스 종료를 확인한 뒤 index-unlock으로 해제한다. 읽을 수 없는 색인 항목은 사용자 승인을 받아 index-resolve로 정리한다. 작업 폴더가 남아 있으면 기준 tree와 같을 때만 정리하며, 항목은 지우지 않고 정리 기록을 남긴다.
- **운용 규칙:** 작업 폴더 하나에는 Run을 하나만 진행하고, 승계는 HOLD 메시지에 적힌 Run에만 한다.

실제 Orca Run과 강제 종료(SIGKILL) 상황은 검증하지 않았다.
