![Coding Flow 워드마크와 두 경로가 리뷰에서 만나는 모습](docs/assets/coding-flow-title.jpg)

[English](README.md) · **한국어** · [v4.1.0 다운로드](https://github.com/soom-kang/coding-flow/releases/tag/v4.1.0) · [변경 기록](CHANGELOG.md)

# Coding Flow 4.1 · Adaptive Lean Plus

Orca에서 **Astra 6.3**이 작업 범위와 위험을 판단하고 구현과 검증을 조율합니다. 예를 들어 기존 검사로 확인할 수 있는 CLI 오류 수정은 S로 처리할 수 있습니다. 같은 수정에 새 테스트 파일이 필요하면 최소 M으로 분류하고 독립 리뷰를 추가합니다.

**Policy 7 기본값**은 구현 위임과 Standard 속도입니다. S/M 직접 구현은 기본 OFF입니다. 실사용 비교가 끝나지 않아 토큰이나 시간 절감률은 아직 확인되지 않았습니다.

[시작하기](#시작하기) · [아키텍처](#아키텍처) · [등급 판정](#등급-판정) · [실험 옵션](#실험-옵션) · [실행과 복구](#실행과-복구)

## 시작하기

1. Git과 Node.js 22.20.0 이상을 준비하고 이 저장소의 루트에서 실행합니다.

   ```sh
   npx skills add ./skills --global --skill coding-flow --agent codex claude-code
   ```

   프로젝트에만 설치하려면 대상 프로젝트에서 `./skills`를 이 저장소의 `skills` 절대 경로로 바꾸고 `--global`을 생략합니다. 오프라인 설치 시에는 [릴리스 파일의 체크섬](docs/validation.md#verify-a-release-download)을 확인하세요.

2. Orca에서 대상 Git 프로젝트를 열고 Codex **`gpt-6.3-astra` · `high`**를 선택합니다. 기존 `xhigh` 세션도 허용합니다. Python 3.10+, Orca CLI와 `orchestration` 스킬, 배정될 모델의 사용 권한이 필요합니다. Fast는 해당 작업에서 명시적으로 요청한 경우에만 사용합니다.

3. 아래처럼 원하는 동작과 수용 기준을 함께 요청합니다. 텍스트 명령을 스킬에 연결한 Orca 채팅에서는 `/coding-flow`도 사용할 수 있습니다.

   ```text
   $coding-flow CLI에서 빈 라벨이나 공백뿐인 라벨은 종료 코드 2로 거부해 주세요.
   정상 라벨은 앞뒤 공백까지 그대로 출력하고 기존 CLI 검사로 확인해 주세요.
   ```

> **제한된 환경에서는 요청 전에 권한을 확인하세요.** 테스트한 macOS `workspace-write` 환경에서 Git 메타데이터 쓰기와 Orca 런타임 연결이 각각 거부됐습니다. [외부 증거 경로](docs/validation.md#sandbox-storage-and-access--2026-12-14)는 Git 쓰기 문제를 해결합니다. Orca 연결이 `EPERM`으로 차단되면 실행을 중단하세요.

## 아키텍처

[![Astra가 범위별 구현을 배정합니다. 변경분을 고정하고 검사한 뒤 S는 수용 단계로, M과 L은 독립 리뷰로 진행합니다.](docs/assets/architecture-ko.svg)](docs/assets/architecture-ko.svg)

- **조정** — Astra가 요청과 [실행 정책](skills/coding-flow/workflow.yaml)을 바탕으로 구현 범위마다 작성자 한 명을 배정합니다. 동시에 실행하는 작업자는 최대 3명입니다.
- **검증** — 작성자가 작업을 마치면 [flow.py](skills/coding-flow/scripts/flow.py)가 Git 트리 지문을 고정합니다. 검사와 리뷰는 같은 지문을 기준으로 하며, 이후 변경이 생기면 이전 결과로 수용할 수 없습니다.
- **전달** — 필수 검사, 독립 리뷰, 해당하는 QA와 승인을 확인하고 `accept`가 `accepted: true`를 반환하면 원래 채팅에 결과를 전달합니다. 외부 전송, 커밋, 푸시, 배포는 별도 승인이 필요합니다.

## 등급 판정

[![Critical 위험을 먼저 확인하고, 여러 작업 범위나 복잡한 계약 또는 미결 설계가 있으면 L입니다. 나머지는 S 조건을 모두 충족하면 S, 아니면 M입니다.](docs/assets/routing-ko.svg)](docs/assets/routing-ko.svg)

아래는 모든 실험을 끈 기본 경로입니다. **Critical은 추가 보호가 필요한 L**입니다. 작업 중 위험이 커지면 쓰기를 멈추고 다시 분류합니다. 한 Run 안에서는 등급을 낮출 수 없습니다.

| 등급 | 판정 기준 | 구현 | 검사 후 필수 리뷰 |
| --- | --- | --- | --- |
| **Critical (L)** | 구조적 리팩터링, 인증·결제·권한, Kubernetes 운영, 데이터 이전·손실, 동시성, 개인정보 노출, 권한 경계 | Astra 6.3 `xhigh` | Sonnet 5.5와 Opus 5.5가 각각 `high`로 독립 리뷰 |
| **L** | 쓰기 범위가 여럿이거나 계약이 복잡하거나 설계 결정이 남아 있음 | Sol 6.2 `high` | Sonnet 5.5 `high` |
| **S** | 수정 방법이 확실한 저위험 작업, 한 범위, 파일 3개 이하, 기존 검사로 모든 기준 검증 가능. 기능 추가·UI 변경·새 테스트·복잡한 로직 없음 | Sol 6.2 `medium` | 별도 리뷰 없음 |
| **M** | L에 해당하지 않으며 S 조건을 충족하지 못함. 기능 추가, 원인 미상, 검증 공백, 검사 기준 변경 등이 포함됨 | Sol 6.2 `high` | Sonnet 5.5 `high` |

설계 결정이 구현을 막을 때만 Opus 5.5 `high`가 설계에 참여합니다. 화면 동작이 달라지면 [Playwright QA](skills/coding-flow/references/review-qa.md)가 필요합니다. Critical에서는 두 리뷰 중 하나라도 확보할 수 없으면 보류합니다.

## 실험 옵션

모두 기본 OFF입니다. `flow init`에서 `--experiment`를 옵션마다 한 번씩 지정합니다.

| 옵션 | 동작과 제한 |
| --- | --- |
| `astra_build` | 일반 위임 구현을 Astra 6.3으로 전환합니다. 기본 `medium`, L·원인 미상·복잡한 로직은 `high`입니다. Critical은 기존 `xhigh`를 유지합니다. |
| `inline_s` / `inline_m` | `astra_build`와 해당 등급의 옵션을 함께 켜면 조건을 만족하는 Astra 조정자가 직접 구현합니다. M 독립 리뷰는 유지합니다. |
| `parallel_review` | Critical의 두 리뷰를 병렬로 요청합니다. 두 판정 모두 필요합니다. |
| `delta_review` | 조건이 맞는 재리뷰에 이전 후보 이후의 변경분을 제공합니다. 기본 재리뷰는 전체 변경분을 확인합니다. |

[직접 구현 조건](skills/coding-flow/references/inline.md)은 신뢰할 수 있는 단일 사용자 로컬 환경, 단일 쓰기 범위, 재사용 가능한 문맥, 확인된 신원과 승인입니다. S는 수정할 소스 파일을 명시해야 합니다. 검증 공백이나 긴 문맥은 위임 사유이며, 신원이나 승인이 불확실하면 보류합니다.

## 실행과 복구

[조정 명령](skills/coding-flow/references/conductor.md)의 `flow preflight`는 Run을 만들지 않고 저장 경로와 Git 스냅샷을 점검합니다. `CODING_FLOW_EVIDENCE_ROOT`를 지정했다면 재개할 때도 같은 비공개 경로를 사용합니다. 저장소의 [P4 평가 도구](scripts/p4.py)는 별도 승인을 받은 비교 평가용이며 일반 실행에는 필요하지 않습니다.

| 상태 | 다음 행동 |
| --- | --- |
| `HOLD` | 신원·승인·범위 충돌을 확인하고 불확실성이 해소될 때까지 기다립니다. |
| `BLOCKED` | 실행 환경 또는 만료된 QA 등 막힌 조건을 해결하고 새 근거를 확보합니다. |
| `FAIL` | 기존 작성자에게 지적 사항을 모아 전달합니다. 수정은 최대 두 차례이며 새 후보에 대해 다시 검증합니다. |

기존 Run은 [원래 패키지·소유자·작업 공간](skills/coding-flow/references/legacy.md)에서 재개합니다. [로컬 계측](skills/coding-flow/references/metrics.md)은 검증된 사용량 기록을 집계합니다. [검증 기록](docs/validation.md)에서 오프라인 검사와 실사용 검증의 범위를 확인할 수 있습니다.

[스킬](skills/coding-flow/SKILL.md) · [위임 패킷](skills/coding-flow/references/packets.md) · [다이어그램 모음 HTML](docs/assets/coding-flow.html#architecture-ko) · [MIT 라이선스](LICENSE)
