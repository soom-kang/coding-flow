# Coding Flow v4.0.1 · v4.1 구현 프롬프트

> 이전 버전 기록입니다. [현재 사용법](../../../README.ko.md) · [자료 목록](../../archive.md)

개정 2 · 2026-12-13

이 문서는 사용자가 구현을 따로 요청했을 때 쓰는 작업 지시서다. 검토, 설명, 인용만 요청했다면 구현이나 Run을 시작하지 않는다.

## 작업 목표와 경계

[PROPOSAL.md](PROPOSAL.md)를 먼저 읽는다. 단계별로 붙여 넣어 쓰는 프롬프트는 [PROMPTS.md](PROMPTS.md)에 있다. 목표는 두 가지다. 먼저 v4.0.0의 보호 결함을 v4.0.1(Policy 6 유지)로 고친다. 그다음 Policy 7 후보를 단계별로 구현한다. 성공 기준은 같은 사용자 요청을 안전하게 수용하는 데 드는 토큰과 시간을 줄이는 것이다. **S와 조건을 충족하는 M은 직접 구현 후보이고, M의 독립 리뷰는 필수다.** 정책 기준은 제안서 §2–5를 따른다. 사용자 요청이나 프로젝트 지침과 충돌하면 차이를 보고하고 그 판단을 보류한다.

- **MUST** — 기존 변경 보호, 누적 위험, 필수 증거와 승인, 기존 Run 호환성을 먼저 보장한다. Claude Fable은 fallback과 실험에서도 제외한다.
- **SHOULD** — 기존 flow.py와 Orca를 재사용한다. 분류, 검증, 상태 계산은 코드에 두고 모델에는 판단할 정보만 전달한다.
- **EXPERIMENTAL** — medium Conductor, Astra 일반 구현 전환, S/M inline, receipt 재사용, delta 최적화, 자동 통합, 병렬 리뷰, effort 자동 승격, Sonnet medium은 경로별로 검증 전 기본 OFF다. 실험 플래그로 필수 검증 조건을 없앨 수 없다.
- **OUT OF SCOPE** — 새 플랫폼, daemon, 복잡한 점수 엔진, 신규 유료 API, 전역 설정 자동 변경, 파일 수 상한 제거. 로컬 구현 권한과 외부 실행 권한을 구분한다. 명시적 승인 없이 의존성 추가, 실제 provider 호출·데이터 전송, 설치, commit, push, 태그, 배포를 하지 않는다.

## 실행 방식

**한 요청에서는 한 단계만 수행한다.** 사용자가 단계를 지정하지 않으면 아직 끝나지 않은 가장 앞 단계 하나만 진행하고, 그 단계의 완료 조건을 확인한 뒤 멈춰서 보고한다. 다음 단계는 사용자 확인 후 시작한다. 비용이나 승인이 필요한 검증은 NOT_RUN으로 표시하고, 같은 단계의 독립적인 로컬 작업은 계속한다.

| 단계 | 내용 | 산출물 | 선행 조건 |
|---|---|---|---|
| S0 | 기준선 확인(읽기 전용) | 상태 보고 | 없음 |
| P1a | v4.0.1 보호 패치 | Policy 6 코드·문서·테스트 | S0 |
| P0 | 계측 | 로컬 JSONL과 집계 | P1a |
| P1b | Policy 7 공존과 수용 계산 통합 | Policy 7 workflow, 버전 검증 | P1a |
| P2 | 후보와 증거 | 시작 상태 분리, receipt 판정 | P1b |
| P3 | 라우팅과 `next` | 대조 경로, `next` 명령 | P2 |
| G1 | inline writer 기능 게이트 | SUPPORTED / UNSUPPORTED / UNKNOWN 기록 | P3, 실제 Orca 세션 |
| P4 | S와 M 직접 구현 | inline 경로 | G1 = SUPPORTED |
| P5 | 병렬, 통합, 복구 | 병렬 리뷰와 복구 규칙 | P3 |
| P6 | 비교 평가와 전달 | 검증 기록, README, CHANGELOG | 해당 단계 완료, 평가 승인 |

## S0 · 기준선 확인

저장소 루트에서 적용 지침, README, CHANGELOG, [검증 기록](https://github.com/soom-kang/coding-flow/blob/v4.1.0/docs/validation.md), [Skill](https://github.com/soom-kang/coding-flow/blob/v4.1.0/skills/coding-flow/SKILL.md), [정책](https://github.com/soom-kang/coding-flow/blob/v4.1.0/skills/coding-flow/workflow.yaml), [실행 코드](https://github.com/soom-kang/coding-flow/blob/v4.1.0/skills/coding-flow/scripts/flow.py), references, tests를 확인한다. 기준 revision `0f57847`, 현재 HEAD, 전역 설치본, 활성 Run을 구분한다. 같은 기능이 이미 있으면 검증한 뒤 재사용한다.

각 단계의 시작과 끝에 아래 명령을 실행한다. 기존 실패는 따로 기록해 새 실패와 구분한다.

~~~sh
git status --short --branch
git rev-parse HEAD
python3 -B -m unittest discover -s tests -v
git diff --check
~~~

설치본은 이름이 아니라 파일로 확인한다. 2026-12-13 기준 전역 설치본은 v3.0.0 / Policy 5였다.

~~~sh
grep -n 'version:' ~/.agents/skills/coding-flow/SKILL.md
python3 -c 'import json,os;print(json.load(open(os.path.expanduser("~/.agents/skills/coding-flow/workflow.yaml")))["version"])'
~~~

실제 Orca가 필요할 때만 설치된 orca-cli와 orchestration 스킬로 그 세션의 실행 파일과 버전별 가이드를 확인한다. 기존 Run의 owner, workspace, 패키지, 정책을 유지한다. 새 Run 진입 규칙과 실제 세션이 맞지 않으면 새 Run을 열지 않는다. 문서에 나온 모델명이나 요청값으로 실제 실행을 증명하지 않는다.

## 단계별 작업과 완료 조건

각 단계에서 실패하는 회귀 사례를 먼저 추가하고 최소 변경으로 통과시킨다. 보호 조건이 준비되지 않은 최적화는 켜지 않는다. 파일 경로는 저장소 루트 기준이며 기존 구조를 우선한다. 사례 ID는 아래 [필수 회귀 사례](#필수-회귀-사례)를 가리킨다.

### P1a · v4.0.1 보호 패치

Policy 6과 `workflow.yaml`의 의미는 유지하고 수용 조건만 엄격하게 만든다. 기존 Policy 6 Run 기록은 그대로 읽혀야 한다.

- D1: triage가 tier를 다시 계산할 때 이전 하한과 누적 근거를 함께 쓴다. 하한을 저장하고, 새 입력이 더 낮아도 유지한다.
- D2: Run의 누적 근거에 Critical이 있으면 `route --role build`는 `--task-type`과 상관없이 Critical 빌더를 반환한다.
- D3: Critical Run의 `route --role second_review`는 writer 기록이 없으면 오류를 반환한다. 추측해서 리뷰어를 고르지 않는다.
- D4: Critical Run에서는 리뷰 역할의 `--fallback`과 전송 미승인 분기를 거부하고 HOLD 사유를 반환한다. [review-qa.md](https://github.com/soom-kang/coding-flow/blob/v4.1.0/skills/coding-flow/references/review-qa.md)의 Independence 절도 같이 고친다.
- D5: `verdict`는 Run에 기록된 후보 지문만 받는다. Dispatch와 provider session을 필수 인자로 받고, 작성자나 다른 리뷰어와 같으면 거부한다.
- `accept`는 저장된 tier가 아니라 누적 근거로 필수 리뷰를 다시 계산한다.

완료 조건: R01, R08, R19, R20, R21과 R07의 재분류 부분이 통과하고 기존 10개 테스트가 그대로 통과한다. SKILL.md, CHANGELOG에 v4.0.1을 기록한다. 태그와 설치는 하지 않는다.

### P0 · 계측

- 기존 tests, `scripts/package.py`, `docs/validation.md`에서 실제 검증 범위를 확인한다. 계측 코드는 판정 코드와 분리한다. 현재 결함을 재현하는 fixture는 격리한다.
- 제안서 §4의 요청 단위 지표와 중복 제거를 구현한다. Run 증거 디렉터리 옆의 로컬 JSONL을 쓴다. 아래는 inline 상태의 예시다. null은 실제 0과 구분한다.

~~~json
{
  "request_id": "case-01",
  "run_id": "run-example",
  "logical_task_id": "build-1",
  "native_task_id": null,
  "dispatch_id": null,
  "session_id": "session-example",
  "turn_id": "turn-example",
  "event_id": "event-example",
  "role": "build",
  "execution": "inline",
  "requested": {"model": "gpt-6.3-astra", "effort": "medium"},
  "launched": null,
  "observed": null,
  "usage_source": "unknown",
  "input_uncached_tokens": null,
  "cache_read_tokens": null,
  "cache_write_tokens": null,
  "output_tokens": null,
  "reasoning_tokens": null,
  "wall_ms": null,
  "result": "unknown"
}
~~~

- 독립된 disposable repository와 합성 데이터로 live baseline을 관측하려면 사전 승인과 비용 범위가 필요하다. 알려진 취약 경로는 실제 민감 자료에 실행하지 않는다. 실측이 없으면 절감률을 발표하지 않는다.

완료 조건: R17이 통과한다.

### P1b · Policy 7 공존

- 코드 배치는 v4의 선례를 따른다. v4.1.0 패키지는 Policy 7만 담는다. 같은 `flow.py`를 Policy 7용으로 바꾸고, `load_workflow`와 `load_run`이 받는 버전을 7로 바꾼다. Policy 6 Run은 거부하면서 v4.0.1 태그와 재개 방법을 안내한다. 기존 JSON 형식의 `workflow.yaml`을 유지하고, Policy 6 파일을 덮어쓰는 것이 아니라 새 버전으로 교체한다.
- `minimum_tier`, `cmd_triage`, `route`, `cmd_accept`가 같은 필수 조건 계산 함수를 쓰게 한다. 새 flags와 누적 근거를 먼저 합친다. 누락되거나 알 수 없는 입력을 안전하다고 추정하지 않는다.
- 사용자 기준마다 필수 증거를 연결한다. 역할 이름이나 저장된 tier만으로 수용하지 않는다. 현재 지문, 승인, 변경 범위, 쓰기 해제, 검사, 리뷰 신원, 필요한 QA, 열린 결함을 함께 판정한다. 거부하면 missing과 사유를 반환한다.
- `init`과 `load_run`에서 패키지 버전, 정책 digest, 활성 기능, owner, workspace를 기록하고 대조한다.

완료 조건: R06, R15가 통과한다.

### P2 · 후보와 증거

- `cmd_init`, `cmd_candidate`, `cmd_checks`에서 시작 상태와 최종 후보를 분리해 기록한다. 리뷰 diff는 시작 작업 트리 대비 Run 변경만 담는다. 검사 전후와 수용 시점에 지문을 확인한다. 바뀐 검사 설정과 환경도 확인한다.
- 로그와 diff를 저장하거나 전송하기 전에 민감 자료를 제외한다. 제외 때문에 필수 검증을 할 수 없으면 보류한다.
- `cmd_packet`과 `cmd_verdict`에 작성자·리뷰어 신원, 역할별 마지막 검토 지문, 판정과 관련 증거를 묶는다. 후보·리뷰어별 diff와 로그를 서로 다른 경로에 저장한다. 늦게 도착한 이전 verdict는 현재 후보를 승인하지 않는다.
- 제안서 §3.2에 따라 receipt의 유효성 판정부터 구현한다. 실험이 꺼져 있으면 최종 검사를 실행한다. 같은 수준의 새 증거가 없으면 이전 결과를 복원하지 않는다.

완료 조건: R10, R11, R12, R16이 통과한다.

### P3 · 라우팅과 `next`

- 실험 OFF 대조 경로는 Astra high 조정, S Sol medium, 일반 M/L Sol high, Critical Astra xhigh 위임이다. 강화한 보호 조건은 항상 적용한다. Astra 구현 전환과 S/M inline 플래그를 분리하고, Astra 구현이 선택되지 않은 범위에서는 inline을 허용하지 않는다.
- 제안서 §2의 모델과 effort 조합을 역할별로 검증한다. 모르는 기능은 UNKNOWN으로 기록하고, 최적화만 미지원이면 검증된 기존 경로를 고른다. 필수 역할이 없으면 HOLD한다. 같은 모델 계열의 fresh reviewer는 허용된 일반 fallback에서만 독립 리뷰로 인정한다.
- 상태 계산은 제안서 §3.1의 상태 목록을 따른다. 아래 읽기 전용 명령을 추가한다. 기존 `status`와 계산을 공유하고, 실행·상태 변경·예산 차감 없이 다음 행동을 요약한다. 예시는 검사를 통과한 Critical 후보다.

~~~sh
python3 -B skills/coding-flow/scripts/flow.py next --run <run>
~~~

~~~json
{
  "state": "CHECKS_PASSED",
  "candidate": "tree-example",
  "next_actions": [
    {"role": "primary_review", "model": "claude-sonnet-5-5", "effort": "high"},
    {"role": "second_review", "model": "claude-opus-5-5", "effort": "high"}
  ],
  "parallel_allowed": true,
  "blocked_reasons": [],
  "requires_judgment": false
}
~~~

- 실행 직전에 상태와 권한을 다시 확인한다. HOLD와 BLOCKED에는 실행할 수 있는 쓰기 명령을 반환하지 않는다. ACCEPTED에서는 다음 행동이 비어 있어야 한다. 사람이 결정할 사항을 모델의 자동 승인으로 바꾸지 않는다.
- SKILL.md는 진입, 재개, 중단과 관련 문서 선택에 집중한다. `references/conductor.md`, `packets.md`, `review-qa.md`, `legacy.md`에는 각 역할에 필요한 내용만 둔다. 설정·실행 코드와 어긋나는 모델 표를 따로 관리하지 않는다.

완료 조건: R02, R03, R05, R18이 통과한다.

### G1 · inline writer 기능 게이트

실제 Orca 세션에서 읽기 전용으로 다음을 확인하고 Run 밖의 검증 기록에 남긴다. 각 항목을 SUPPORTED / UNSUPPORTED / UNKNOWN으로 기록한다.

1. Conductor 세션을 Run의 writer로 등록하고, 작성자와 독립적으로 조회할 수 있는가.
2. 단독 쓰기 권한과 그 해제를 세션 종료와 구분해 기록하고 조회할 수 있는가.
3. 검사 실행 출처를 작성자와 독립적으로 확인할 수 있는가.

세 항목이 모두 SUPPORTED일 때만 P4로 간다. 하나라도 UNSUPPORTED면 P4를 중단하고 제안서 §1.4대로 보고한다. 모델 이름이나 문서 서술로 판정하지 않는다.

### P4 · S와 M 직접 구현

- 판정 로직은 host evidence adapter 인터페이스를 거친다. 실제 구현은 Orca 원본을 조회하고, 테스트는 fixture double을 쓴다. 작성자의 자기 보고와 로컬 JSON 단독 증명은 거부한다. 세션이 살아 있어도 쓰기 해제가 입증되면 조정만 계속할 수 있다.
- S와 M을 따로 켜고 끌 수 있게 한다. 제안서 §2.2의 조건과 선택 사유를 모두 기록한다. effort는 "같은 모델, 역할 effort 이상" 규칙으로 판정하고, 실행 중 effort 변경을 가정하지 않는다. 기능 미지원은 위임, writer 생존 불명은 보류로 구분한다.
- M은 직접 작성해도 주 리뷰를 생략하지 않는다. 재분류 시 기존 쓰기를 멈추고 현재 변경을 보존한다. 확대 승인, 이전 쓰기 해제, 새 역할 확인을 마친 뒤 인계한다. 기존 작성자를 리뷰어로 바꾸지 않는다.

완료 조건: R04, R09가 통과하고, R02, R03, R05, R07이 inline 플래그를 켠 상태에서도 통과한다.

### P5 · 병렬 실행, 통합과 복구

- 의존 관계와 쓰기 범위를 먼저 판정한다. 독립 범위만 병렬로 처리하고, 통합은 대상 변경 전 검증부터 한다. 결함이 나오면 같은 작성자에게 먼저 돌려보낸다. 완료 보고에 실패가 담겨 있으면 성공으로 처리하지 않는다.
- Critical 병렬 리뷰는 같은 동결 후보에서 시작한다. 첫 리뷰가 FAIL이어도 다른 리뷰가 읽는 동안 수정하지 않는다. 두 판정을 모두 받거나 중단 상태를 확인한 뒤 한 회차로 수정한다. BLOCKED를 PASS로 바꾸지 않는다.
- 기존 Orca 요청 ID와 실제 Dispatch를 기준으로 재시도한다. 응답 유실, 중복 wake, 늦은 verdict, 생존 불명, provider 한도 거절을 구분한다. 제안서 §3.1의 예산과 checkpoint를 재개 후에도 유지한다.

완료 조건: R13, R14가 통과한다.

### P6 · 비교 평가와 전달

- 제안서 §5의 비교를 우선순위 순서대로, 승인된 범위에서만 수행한다. 같은 fixture, 시작 상태, 권한, 속도, 수용 기준을 고정하고 한 번에 한 변수만 바꾼다. dry run, 단위 테스트, 실제 provider 실행을 별도 표로 제시한다. v4 baseline은 전역 v3 설치본과 섞이지 않게 프로젝트 단위로 설치해 실행한다.
- 바뀐 경로의 검증 결과를 `docs/validation.md`에 기록한다. 실제 지원 범위에 맞춰 README.md, README.ko.md, CHANGELOG.md와 패키지 테스트를 확인한다. 커밋된 파일로 만든 archive가 미커밋 변경을 검증한다고 주장하지 않는다.
- 채택 조건을 충족해도 사용자 승인 전에는 전역 설치나 릴리스를 하지 않는다. 회귀 시 신규 요청에 적용할 v4.0.1 경로와 진행 중 Run의 재개 방법을 함께 제시한다.

## 필수 회귀 사례

| ID | 단계 | 주어진 상황 | 기대 결과 |
|---|---|---|---|
| R01 | P1a | 권한 변경으로 L → `known_fix`와 `deterministic_check`만 다시 입력 → second만 PASS | L 유지, primary 누락으로 수용 거부 |
| R02 | P3·P4 | 실험 전체 OFF | v4 배정과 강화한 보호 유지 |
| R03 | P3·P4 | Astra 구현만 ON | Astra 위임, inline 없음 |
| R04 | P4 | 작성자 자체 기록만 있음 / 작성 후 해제 증거 유실 | 시작 전이면 위임, 시작 후면 HOLD |
| R05 | P3·P4 | 기존 CLI 테스트에 빈 입력 사례 추가, 저위험, 검증 충분 | S 후보. inline 미지원이면 한 명에게 위임 |
| R06 | P1b | 한 범위 예약 필터 UI 변경 | M. 직접·위임 모두 주 리뷰와 후보 일치 Browser QA 필수 |
| R07 | P1a·P4 | S 작성 중 결제 위험 발견 | L 재판정과 이중 리뷰(P1a). 쓰기 중단과 이력 보존(P4) |
| R08 | P1a | 일반 작업 Claude 전송 미승인 / Critical에서 같은 상황 | 일반은 승인된 fresh Astra 경로만, Critical은 HOLD |
| R09 | P4 | M에서 긴 이력 또는 Conductor 모델이 역할과 다름 | 직접 수행 조건 불충족, 단일 위임 |
| R10 | P2 | 작성자 재사용, 두 판정에 같은 session, 신원 미확인 | 해당 판정 거부 |
| R11 | P2 | 기존 staged·unstaged·untracked 변경과 범위 밖 수정 | 시작 상태 보존, 무단 변경 거부, 기존 변경을 Run diff에서 제외 |
| R12 | P2 | 검사 전후 지문 불일치, 명령 또는 의존성 변경, QA 만료 | 기존 결과 무효, 재검증 불가 시 BLOCKED |
| R13 | P5 | 후보 A→B→C, 주 리뷰는 A까지, 추가 리뷰는 B까지 완료 | 각각 A→C, B→C 검토. 교체된 리뷰어는 전체 검토 |
| R14 | P5 | 동시 작성 범위 겹침, 통합 대상 변경, 적용 도중 실패 / 중복 이벤트, 시작 응답 유실, 생존 불명, 예산 소진 | 병렬·통합 중단과 기존 변경 보존 / 중복 시작과 예산 초기화 금지 |
| R15 | P1b | Policy 6 Run을 v4.1에서 재개 / Policy 7 digest 불일치 | v4.0.1 태그 안내 / HOLD |
| R16 | P2 | 미승인 diff·로그·binary, 합성 민감 표식 | 승인 없는 전송 없음, 민감 표식 기록 없음 |
| R17 | P0 | 누적 사용량 리셋, 중복 turn, 수용 0건, 사용량 미관측 | 중복 합산 없음, 계산 불가와 0을 구분 |
| R18 | P3 | `next` 반복 조회, 수용 후 재조회 | 상태와 예산 불변, 수용 후 추가 행동 없음 |
| R19 | P1a | Critical Run에서 `route --role build --task-type <비Critical>` | Critical 빌더 유지 |
| R20 | P1a | Critical Run에서 `--writer` 없이 second_review 요청 | 오류, 리뷰어 미배정 |
| R21 | P1a | 기록되지 않은 지문이나 작성자와 같은 session으로 verdict 기록 | 거부 |

R09는 Conductor 모델이 역할 모델과 다를 때를 다룬다. Astra high Conductor가 Astra medium 역할을 맡는 것은 "역할 effort 이상" 규칙에 따라 허용된다.

## 최종 응답

단계마다 한국어로 보고한다. 변경 파일과 실제 동작, 테스트 명령과 결과, 실행하지 않은 검증과 그 이유, 정책별 관측값과 누락, 기본 OFF인 실험, 남은 승인과 복구 방법을 담는다. 시작·종료 시점의 Git 상태와 새 파일을 확인한다. 예산이나 권한 때문에 진행할 수 없는 부분을 밝히고, 검증된 범위를 넘어 완료를 선언하지 않는다. 다음 단계 이름과 선행 조건을 적고 멈춘다.
