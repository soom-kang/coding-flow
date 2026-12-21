# Coding Flow 토큰·시간 과다 문제 진단과 Lean 구조 제안

> 이전 버전 기록입니다. [현재 사용법](../../../README.ko.md) · [자료 목록](../../archive.md)

- 대상: `coding-flow` v3.0.0 (workflow policy 5)
- 작성일: 2026-12-12
- 반영: 패키지 v4.0.0(policy 6)에 구현했습니다. Astra는 6.3(`gpt-6.3-astra`)으로 올렸습니다.
- 그림: [architecture-delta.html](architecture-delta.html) (현재 → 제안 구조 비교), [tier-routing.html](tier-routing.html) (등급별 라우팅)

## 요약

v3는 비용이 가장 높은 Astra xhigh가 Run 전체에 상주하면서 규칙 문서를 해석하고, 역할마다 새 세션을 띄워 저장소를 다시 읽게 합니다. 작업 하나가 Codex 한도의 40% 이상을 쓴다는 관찰(사용자 테스트 결과)은 이 구조와 잘 맞습니다. 다만 단계별 토큰 분포는 아직 측정하지 않았으므로 아래 원인의 비중은 **확인 필요**입니다.

제안하는 Lean 구조의 핵심은 세 가지입니다.

- **판단만 LLM에 맡깁니다.** 상태 기록·영수증·지문 계산은 스크립트가 하고, Astra는 등급 판정과 최종 수용 같은 판단 지점에서만 high로 호출합니다.
- **작업 크기만큼만 씁니다.** S/M/L 등급으로 나눠 M 기준 세션 수를 5~9개에서 2~3개로 줄입니다.
- **Codex는 쓰고, Claude는 봅니다.** 한도가 넉넉한 Codex가 긴 구현 세션을 맡고, Claude는 diff 리뷰·브라우저 QA·L 등급 설계처럼 입력이 작고 판단 가치가 큰 일만 맡습니다.

## 1. 현재 구조의 문제

근거는 `skills/coding-flow/workflow.yaml`, `SKILL.md`, `references/*.md`입니다.

### 1.1 가장 비싼 모델이 상주 코디네이터입니다

`workflow.yaml`의 `coordinator`는 `gpt-6.2-astra` / `xhigh`입니다. 코디네이터는 Run을 만들고, Task를 나누고, 워커가 끝날 때마다 Orca가 깨워 다음 행동을 정합니다(`scheduling.md`). 깨어날 때마다 지금까지 쌓인 대화, 워커 보고, 규칙 문서를 다시 읽고 xhigh로 추론합니다. Run이 길어질수록 호출당 입력이 커지므로 비용이 단계 수보다 빠르게 늘어날 수 있습니다(추정, 확인 필요).

### 1.2 코디네이터가 규칙 해석과 기록에 추론을 씁니다

코디네이터가 읽어야 하는 문서는 `SKILL.md`, `workflow.yaml`, `references/` 최상위 문서만 합쳐 73,638 bytes입니다. 여기에 `orchestration` 스킬과 Orca 가이드가 더해집니다. 내용도 판단보다 절차 확인이 많습니다.

- policy 1~5 판별과 v1~v4 보관 entry 선택
- adaptive router의 `--pins` digest 기록과 재개 시 대조
- quota 관측값의 70/85/95% 구간, 120초 만료, bucket 판별
- Dispatch·provider session ID 대조, 요청·실행·관측 model/effort 분리 기록
- 후보 지문(candidate fingerprint) 고정과 재확인
- Opus·Sonnet 거부 시 fallback 자격 판정과 재시도 슬롯 예약

대부분 결정적(deterministic)인 규칙이라 코드로 처리할 수 있는데, 지금은 xhigh 모델이 매번 문서를 읽고 따집니다.

### 1.3 역할마다 새 세션을 띄워 같은 맥락을 다시 모읍니다

Standard 경로(`routes.standard`)는 9단계이고, 실제로 뜨는 세션은 5~9개입니다.

| 단계 | 세션 | 조건 |
|---|---|---|
| 코디네이터 | Astra xhigh | 항상 |
| 설계 | Opus high/xhigh | 항상 |
| UI/UX 설계 | Astra | 화면 변경 시 |
| 구현 | Sol xhigh 또는 Astra xhigh | 항상, 범위별 1개 이상 |
| 테스트 코드 | Sol high | 새 테스트가 필요할 때 |
| 통합 | Codex 워커 | 여러 worktree를 합칠 때 |
| 독립 리뷰 | fresh Astra xhigh | 항상 |
| 브라우저 QA | Sonnet high | 브라우저 동작 변경 시 |
| 문서 | Sol medium | 항상 |

패킷은 self-contained여야 하고, 리뷰어는 이전 맥락을 일부러 받지 않습니다(`review-recovery.md`). 그래서 세션마다 `AGENTS.md`·프로젝트 지침·관련 코드를 처음부터 다시 읽습니다. 워커가 이 스킬을 불러오면 `SKILL.md`의 "Identify the caller" 절차도 다시 읽습니다.

### 1.4 기본 effort가 높습니다

일반 구현이 Sol **xhigh**, 리뷰가 Astra **xhigh**, 코디네이터가 **xhigh**입니다. policy 5 router가 일부 작업을 medium/high로 낮출 수 있지만, 그 판단 자체를 xhigh 코디네이터가 입력 JSON을 만들어 수행합니다.

### 1.5 작은 작업에도 무거운 관문이 붙습니다

`simple_code` 경로도 독립 리뷰(fresh Astra xhigh), 기술 수용, 문서 세션, 전달 단계를 모두 거칩니다. 리뷰에서 수정이 나오면 수정 후 다시 fresh Astra xhigh 리뷰를 엽니다. 한 줄 버그 수정도 최소 4개 세션이 필요합니다.

### 1.6 규칙 문서가 버전별로 누적됩니다

`references/v1`~`v4`에 이전 entry와 절차가 그대로 남아 있습니다. 새 Run에서는 읽지 않더라도, 재개 판단과 정책 선택 단계에서 코디네이터가 고려해야 할 경우의 수가 늘어납니다.

## 2. 제안 구조: Lean Coding Flow

구조 비교 그림: [architecture-delta.html](architecture-delta.html)

### 2.1 원칙

1. **상태는 파일에, 판단은 모델에.** Run 상태는 `run.json`에 두고 스크립트(`flow` CLI)가 갱신합니다. 모델은 매번 전체 기록 대신 현재 단계에 필요한 요약만 받습니다.
2. **맥락은 한 번만 모읍니다.** Conductor가 Run 시작 시 Context pack(관련 파일 목록, 저장소 지도, 수용 기준, 실행할 체크 명령)을 만들고 모든 워커가 그것을 읽고 시작합니다.
3. **세션은 이어 씁니다.** 리뷰 지적 수정은 같은 build 세션에서 이어 하고, 재리뷰는 변경분만 봅니다.
4. **독립성은 모델 교차로 확보합니다.** 같은 Astra를 fresh로 다시 띄우는 대신 다른 제공자(Claude Sonnet)가 리뷰합니다. 작성자와 다른 모델 계열이라 같은 실수를 공유할 가능성이 낮고, diff만 보므로 입력이 작습니다.

### 2.2 구성 요소

| 구성 요소 | 담당 | 하는 일 |
|---|---|---|
| Conductor | `flow` 스크립트 + Astra high | 등급 판정, Task 생성, 상태 기록, 최종 수용 판단 |
| Context pack | 스크립트가 생성, 필요 시 Sol medium이 요약 | 저장소 지도·수용 기준·체크 명령을 파일 하나로 제공 |
| Design (L 등급만) | Claude Opus high | 설계 문서 `plan.md`와 Task 분할안 |
| Build | Codex Sol high (어려운 범위는 Astra xhigh) | 구현, 테스트 작성, 변경 노트를 한 세션에서 처리 |
| Review + QA | Claude Sonnet high | diff와 체크 결과만 보고 리뷰, UI 변경이면 Playwright로 확인 |

### 2.3 등급별 라우팅

라우팅 그림: [tier-routing.html](tier-routing.html)

| 등급 | 기준 예 | 흐름 | LLM 세션 |
|---|---|---|---|
| S | 한 파일·한 함수, 기존 테스트로 검증 가능 | Sol medium 1세션 → 자동 체크 통과 → 사용자 확인 | 1 |
| M | 기능 하나, 쓰기 범위 하나 | Sol high build → Sonnet diff 리뷰(+QA) → 사용자 확인 | 2 |
| L | 구조 변경, 권한·결제·운영 영향, 여러 쓰기 범위 | Opus 설계 → Sol/Astra 병렬 build → Sonnet 리뷰(필요 시 Astra high 보조) → 사용자 확인 | 3 이상 |

등급 판정은 Astra high 1회 호출로 하고, 결과와 이유를 `run.json`에 남깁니다. 리뷰 수정 반복은 2회로 제한하고, 넘으면 사용자에게 넘깁니다.

### 2.4 Claude·Codex 역할 배분

| 일의 성격 | 제공자 | 이유 |
|---|---|---|
| 긴 쓰기 세션(구현·테스트·통합) | Codex | 한도가 상대적으로 넉넉하고, 맥락을 오래 들고 반복 수정하는 일이 많습니다. |
| 판단 지점(등급, 최종 수용) | Codex Astra high | 짧은 호출로 끝나며, 기존 Orca 소유권 구조를 유지할 수 있습니다. |
| 교차 리뷰·브라우저 QA | Claude Sonnet | 입력이 diff와 체크 결과로 작고, 작성 모델과 다른 시각이 필요합니다. |
| 대규모 설계(L 등급) | Claude Opus | 빈도는 낮지만 설계 오류가 뒤 단계 비용을 크게 키우는 곳입니다. |
| 문서 | 별도 세션 없음 | build가 변경 노트를 쓰고, 사용자 요청이 있을 때만 문서 작업을 엽니다. |

## 3. 현재 · 기대 · 이유

| 영역 | 현재 | 기대 | 이유 |
|---|---|---|---|
| 코디네이터 | Astra xhigh 상주, 매 이벤트마다 전체 맥락 재추론 | 스크립트가 상태 처리, Astra high는 판단 지점에서만 호출 | 가장 비싼 호출의 횟수와 입력 크기를 함께 줄입니다. |
| 규칙 문서 | 약 74KB와 policy 1~5 분기 | 등급별 1쪽 규칙만 로드, 이전 버전은 git 이력으로 이동 | 모델이 읽고 따질 경우의 수를 줄입니다. |
| 세션 수(M 기준) | 5~9 | 2~3 | 같은 맥락을 다시 모으는 횟수를 줄입니다. |
| 맥락 수집 | 세션마다 저장소 재탐색 | Context pack 1회 생성 후 재사용 | 탐색 토큰이 세션 수에 비례하지 않게 합니다. |
| 기본 effort | 구현·리뷰·코디네이터 xhigh | S는 medium, M은 high, xhigh는 L의 어려운 범위만 | 난이도에 맞는 만큼만 추론합니다. |
| 리뷰 | fresh Astra xhigh가 후보 전체 검토, 수정마다 재시작 | Sonnet이 diff와 체크 결과 검토, 재리뷰는 변경분만 | 입력을 줄이고, 교차 모델로 독립성을 유지합니다. |
| QA·문서 | 각각 별도 세션 | QA는 리뷰 세션에서, 문서는 build 노트로 대체 | 짧은 작업에 붙던 세션 기동 비용을 없앱니다. |
| 시간 | 단계마다 Orca 디스패치와 코디네이터 재기동 대기 | S는 단일 세션, M은 build와 리뷰 2회 왕복 | 직렬 관문 수가 줄어 대기 시간이 함께 줄어듭니다. |

절감 폭은 아직 실측하지 않았습니다. 세션 수는 `workflow.yaml` 경로에서 센 값이고, 토큰과 시간의 절감률은 아래 측정으로 확인해야 합니다.

## 4. 유지하는 것

- 사용자 승인 없이 commit·push·배포하지 않는 규칙
- 작성자와 리뷰어를 분리하는 원칙(fresh 동일 모델 대신 교차 모델로 충족)
- 병렬 쓰기는 분리된 worktree와 겹치지 않는 쓰기 범위에서만 허용
- Orca Run·Task·Dispatch를 쓰는 실행 기반

## 5. 위험과 대응

- **리뷰 품질 저하 가능성:** Sonnet high가 Astra xhigh보다 놓치는 결함이 있을 수 있습니다. L 등급과 권한·결제·운영 변경은 Astra high 보조 리뷰를 유지하고, 전환 초기에는 같은 후보를 두 방식으로 리뷰해 결과를 비교합니다.
- **Claude 한도 소진:** 리뷰와 QA가 Claude로 모입니다. diff 기반으로 입력을 줄이고, 한도에 닿으면 Codex Sol high 리뷰로 넘기는 규칙을 하나만 둡니다.
- **Context pack 품질:** 관련 파일을 빠뜨리면 build가 다시 탐색합니다. build가 추가로 읽은 파일을 기록하게 해 다음 pack 생성에 반영합니다.
- **전역 지침과의 충돌:** `~/.claude/CLAUDE.md`가 새 `/coding-flow` 요청을 Astra xhigh 채팅으로 안내하도록 정하고 있습니다. 구조를 바꾸면 이 지침과 `SKILL.md`의 호출자 확인 절차도 함께 고쳐야 합니다.

## 6. 진행 순서 제안

1. **측정 (변경 없음):** 지난 Run 2~3개에서 Codex `turn_context`와 Claude 세션 기록의 턴별 토큰 수와 경과 시간을 단계별로 모읍니다. 코디네이터·리뷰·탐색 중 어디가 큰지 확인해 우선순위를 정합니다.
2. **즉시 효과가 큰 변경:** 코디네이터 effort를 high로 낮추고, 일반 구현을 Sol high로, `simple_code` 경로의 문서 세션을 없앱니다. `workflow.yaml` 수정만으로 가능합니다.
3. **구조 변경:** `flow` CLI와 `run.json`, Context pack 생성기를 만들고 S/M/L 라우팅을 적용합니다. 기존 `scripts/adaptive_route.py`의 결정 로직을 재사용할 수 있습니다.
4. **리뷰 전환:** Sonnet diff 리뷰와 기존 Astra xhigh 리뷰를 같은 후보에 병행해 결함 검출을 비교한 뒤 기본값을 바꿉니다.
5. **정리:** `references/v1`~`v4`를 설치 패키지에서 빼고, 진행 중인 이전 Run은 git 태그 버전으로 재개하게 합니다.
