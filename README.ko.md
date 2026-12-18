![Coding Flow 워드마크와 두 경로가 리뷰에서 만나는 모습](docs/assets/coding-flow-title.jpg)

[English](README.md) · **한국어** · [v4.2.0 다운로드](https://github.com/soom-kang/coding-flow/releases/tag/v4.2.0) · [변경 기록](CHANGELOG.md)

# Coding Flow 4.2 · Adaptive Balanced Routing

Orca에서 **Astra 6.3**이 작업 범위와 위험을 판단하고, 작성자와 독립 검토자를 한 쌍으로 계획해 고정된 후보를 검증합니다. 기존 검사로 확인할 수 있는 저위험 수정은 S로 처리할 수 있습니다. M과 L은 Codex가 구현하고, Run에 AGY 전송 승인이 있으면 일반(비UI) 필수 검토를 AGY(`gemini-4-neon`)에 맡기며 미승인·불가 시 Claude Sonnet으로 대체합니다.

**Policy 8 기본값**은 `--profile standard`, 구현 위임, Standard 속도입니다. `--profile economy`는 `init` 시 Run별로 선택해 고정합니다. **Neon의 리뷰 품질과 Policy 8의 토큰·시간·한도 절감 효과는 실환경에서 측정하지 않았으므로 절감 효과를 주장하지 않습니다.**

[시작하기](#시작하기) · [아키텍처](#아키텍처) · [등급 판정](#등급-판정) · [절약 구성과 실험 옵션](#절약-구성과-실험-옵션) · [실행과 복구](#실행과-복구)

## 시작하기

1. Git과 Node.js 22.20.0 이상을 준비하고 이 저장소의 루트에서 실행합니다.

   ```sh
   npx skills add ./skills --global --skill coding-flow --agent codex claude-code
   ```

   프로젝트에만 설치하려면 대상 프로젝트에서 `./skills`를 이 저장소의 `skills` 절대 경로로 바꾸고 `--global`을 생략합니다. 오프라인 설치 시에는 [릴리스 파일의 체크섬](docs/validation.md#verify-a-release-download)을 확인하세요.

2. Orca에서 대상 Git 프로젝트를 열고 Codex **`gpt-6.3-astra` · `high`**를 선택합니다. 기존 `xhigh` 세션도 허용합니다. Python 3.10+, Orca CLI와 `orchestration` 스킬, 배정될 모델의 사용 권한이 필요합니다. AGY 후보(`--agent antigravity --model gemini-4-neon --effort high`, `gemini-4-hydrogen`)는 `init` 시 `--agy-approval <승인 ID>`를 지정한 경우에만 포함됩니다. Fast는 해당 작업에서 명시적으로 요청한 경우에만 사용합니다.

3. 아래처럼 원하는 동작과 수용 기준을 함께 요청합니다. 텍스트 명령을 스킬에 연결한 Orca 채팅에서는 `/coding-flow`도 사용할 수 있습니다.

   ```text
   $coding-flow CLI에서 빈 라벨이나 공백뿐인 라벨은 종료 코드 2로 거부해 주세요.
   정상 라벨은 앞뒤 공백까지 그대로 출력하고 기존 CLI 검사로 확인해 주세요.
   ```

> **제한된 환경에서는 요청 전에 권한을 확인하세요.** 테스트한 macOS `workspace-write` 환경에서 Git 메타데이터 쓰기와 Orca 런타임 연결이 각각 거부됐습니다. [외부 증거 경로](docs/validation.md#sandbox-storage-and-access--2026-12-14)는 Git 쓰기 문제를 해결합니다. Orca 연결이 `EPERM`으로 차단되면 실행을 중단하세요.

## 아키텍처

[![Astra가 작성자와 필수 검토자를 쌍으로 계획하고 worker-start 전에 결정과 시작 의도를 고정합니다. 후보를 고정·검사한 뒤 필수 리뷰를 거쳐 수용하고, 미해결 작성 변경은 Run 색인으로 확인해 보류합니다.](docs/assets/architecture-ko.svg)](docs/assets/architecture-ko.svg)

- **조정** — Astra가 [실행 정책](skills/coding-flow/workflow.yaml)으로 후보를 읽기 전용(`flow route`)으로 확인하고, 모든 `worker-start` 전에 `decision_id`와 시작 의도를 저장(`flow decide`)합니다. 동시 실행 작업자는 최대 3명입니다.
- **검증** — 작성자가 작업을 마치면 [flow.py](skills/coding-flow/scripts/flow.py)가 Git 트리 지문을 고정하고 `origin_tree` 기준 전체 diff를 만듭니다. effort가 달라도 같은 모델은 자기 변경을 검토할 수 없습니다.
- **전달** — 누적 작성 이력 기준 필수 리뷰, 검사, 해당하는 QA와 승인을 확인하고 `accept`가 `accepted: true`를 반환하면 원래 채팅에 결과를 전달합니다. 외부 전송, 커밋, 푸시, 배포는 별도 승인이 필요합니다.

## 등급 판정

[![Critical 위험을 먼저 확인하고, 여러 작업 범위나 복잡한 계약 또는 미결 설계가 있으면 L입니다. 나머지는 S 조건을 모두 충족하면 S, 아니면 M입니다.](docs/assets/routing-ko.svg)](docs/assets/routing-ko.svg)

아래는 모든 실험을 끈 Policy 8 배정입니다. **Critical은 추가 보호가 필요한 L**입니다. 작업 중 위험이 커지면 쓰기를 멈추고 다시 분류하며, 한 Run 안에서 등급을 낮출 수 없습니다.

| 등급 | 기본 작성 (`standard`) | 절약 구성 작성 (`economy`) | 검사 후 필수 검토 |
| --- | --- | --- | --- |
| **S** | `gpt-6.2-sol medium` | `gemini-4-hydrogen high` (AGY 승인·비테스트 3개 이하 파일 확인 시, 아니면 M으로 상향) | 기존 검사. Hydrogen 작성 시 `claude-sonnet-5-5 high` 추가 |
| **M** | `gpt-6.3-astra medium` | `gpt-6.2-sol high` | `gemini-4-neon high` (AGY 미승인 또는 AGY 작성 이력 시 `claude-sonnet-5-5 high`) |
| **L** | `gpt-6.3-astra high` | `gpt-6.2-sol xhigh` | `gemini-4-neon high` (AGY 미승인 또는 AGY 작성 이력 시 `claude-sonnet-5-5 high`) |
| **M / L UI 변경** | 등급별 작성자 | 등급별 작성자 | `claude-sonnet-5-5 high`와 [Playwright QA](skills/coding-flow/references/review-qa.md) |
| **Critical (L)** | `gpt-6.3-astra xhigh` | 적용하지 않음 (`gpt-6.3-astra xhigh`) | `claude-sonnet-5-5 high`(UI QA 포함)와 `claude-opus-5-5 high` |

설계 결정이 구현을 막을 때만 Opus 5.5 `high`가 L/Critical 설계에 참여합니다(Critical 설계는 대체 없이 HOLD). 선택 지원(UI 변경 시 `gpt-6.1-terra` 캡처 우선, 원인 불명이고 로컬 검색으로 좁히지 못한 M/L은 작성 전 `gemini-4-hydrogen` 탐색 1회)은 수용권이 없으며 불가 시 생략합니다. 조율자가 재현해 `confirm_finding`으로 기록한 결함만 후보를 `FAIL`로 바꿉니다.

## 절약 구성과 실험 옵션

- `--profile economy`는 `flow init` 시 지정해 Run binding에 고정합니다. `inline_s`, `inline_m`, `parallel_review`, `delta_review`, `astra_build` 실험과 함께 켜면 거절됩니다. AGY 작성 이력이 있는 Run(승계 포함)에서도 같은 실험과 Gemini 검토·선택 지원이 제외됩니다.
- 기존 실험 옵션(`astra_build`, `inline_s`, `inline_m`, `parallel_review`, `delta_review`)은 모두 **기본 OFF**를 유지합니다. [직접 구현 조건](skills/coding-flow/references/inline.md)을 참고하세요.

## 실행과 복구

[조정 명령](skills/coding-flow/references/conductor.md)의 `flow preflight`는 Run을 만들지 않고 저장 경로와 Git 스냅샷을 점검합니다. 확인된 `usage_limit_reached`, `spend_limit_reached`, `model_unavailable` 한도만 범위(`model`, `pool`, `provider`, `unknown`, `global`)별로 기록하고 새 가용성 증거로만 해제합니다. 일반 `429`와 통신 단절은 한도로 처리하지 않습니다. Codex 공유 한도와 범위 불명 Codex 한도는 Run을 `HOLD`합니다.

| 상태 | 다음 행동 |
| --- | --- |
| `HOLD` | 조율자 한도, 미확정 시작 의도, 다른 Run의 미해결 변경(아래 참고), 부분 쓰기(`--continues` + `--continue-approval` 승계 또는 `origin_tree` 복원 후 `discard`), 신원·승인·범위 충돌을 해결합니다. |
| `BLOCKED` | 실행 환경 또는 만료된 QA 등 막힌 조건을 해결하고 새 근거를 확보합니다. |
| `FAIL` | 기존 작성자에게 지적 사항(조율자가 재현한 `confirm_finding` 포함)을 전달합니다. 수정은 최대 두 차례이며 새 후보에 대해 다시 검증합니다. |

**미해결 변경 보호.** 같은 Git 저장소의 Policy 8 Run은 모두 `<common>/coding-flow/run-index.json`에 기록됩니다. 수용·승계·폐기되지 않은 작성 변경이나 확정되지 않은 작성자 시작 의도가 남아 있으면 다음 명령이 `HOLD`합니다.

- `flow init`: `--continues` 없이 새 Run을 만들 때. 작업 폴더, 저장소 위치, 증거 폴더 설정을 바꿔도 같습니다.
- `flow init --continues`: 승계할 Run의 계보 밖에 미해결 Run이 있을 때.
- `flow candidate`, `flow accept`: 같은 작업 폴더에 다른 미해결 Run이 있을 때.

작업 폴더 하나에는 Run을 하나만 진행하고, 승계는 `HOLD` 메시지에 적힌 Run에만 합니다. 읽을 수 없는 색인 항목은 사용자 승인을 받아 `flow index-resolve --run <id> --resolve-approval <id>`로 정리합니다. 남은 잠금 파일은 소유 프로세스가 끝났는지 확인한 뒤 `flow index-unlock --approval <id>`로 해제합니다. 저장소를 옮겼거나 강제 종료된 뒤의 복구 절차는 [조정 명령](skills/coding-flow/references/conductor.md)에 있습니다.

진행 중인 Policy 7 Run은 `v4.1.0`으로, 이전 Run은 [원래 패키지·소유자·작업 공간](skills/coding-flow/references/legacy.md)에서 마칩니다. [로컬 계측](skills/coding-flow/references/metrics.md)은 검증된 사용량 기록을 집계합니다. [검증 기록](docs/validation.md)에서 오프라인 검사와 미측정 실환경 검증 항목을 확인할 수 있습니다.

[스킬](skills/coding-flow/SKILL.md) · [위임 패킷](skills/coding-flow/references/packets.md) · [다이어그램 모음 HTML](docs/assets/coding-flow.html#architecture-ko) · [MIT 라이선스](LICENSE)
