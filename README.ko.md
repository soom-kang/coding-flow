# ![Coding Flow](docs/assets/coding-flow-title-v5.png)

[English](README.md) · [전체 문서](README.md#document-index) · [실행 규칙](skills/coding-flow/SKILL.md) · [변경 이력](CHANGELOG.md)

Coding Flow는 Orca에서 기획, 구현, 검토를 서로 다른 세션에 맡깁니다. 사용자는 처음 요청한 대화에서 변경 내용과 확인 결과, 아직 확인하지 못한 범위를 받아 봅니다.

5.0.0의 정책 ID는 `adaptive-planning-v1`입니다. Orca가 작업을 배정하고 기획 책임자(Lead)가 대화에 진행 상태와 판정을 기록합니다. 별도 Python 실행기가 규칙을 강제하지는 않습니다.

## 처음 시작할 때

1. Orca에서 작업할 Git 프로젝트를 엽니다. `orca-cli`와 `orchestration` 스킬, Codex와 Claude를 사용할 수 있는지 확인합니다.
2. [coding-flow 폴더](skills/coding-flow)를 `~/.agents/skills/` 아래에 복사합니다. 이미 설치했다면 [교체 절차](#기존-버전을-교체할-때)를 먼저 따릅니다.
3. 새 세션에서 GPT-6.3 Astra **high**를 선택합니다. 기존 **xhigh** 세션도 사용할 수 있습니다.
4. 원하는 결과와 변경하지 않을 범위를 함께 적습니다.

> $coding-flow 주문 목록에 상태 필터를 추가해 주세요. 새로고침해도 선택을 유지하고 기존 API는 그대로 두세요.

이 요청에서는 Astra와 Opus가 각각 기획안을 만듭니다. Lead가 두 안을 종합하면 Coder가 구현합니다. Reviewer는 변경된 코드를 검토하고 별도 QA 세션은 브라우저에서 상태를 선택한 뒤 새로고침해 결과를 확인합니다.

반면 버튼 문구만 바꾸고 교체할 표현도 정해져 있다면 Lead가 혼자 기획합니다. 이때도 화면 변경이므로 독립 리뷰와 QA를 거칩니다. 명령어 사용법만 물어보면 작업이 시작되지 않습니다.

## 기획과 검토에 누가 참여하나요?

![Lead가 기획을 확정하면 Coder가 구현합니다. Lead는 독립 리뷰와 필요한 QA 결과를 확인한 뒤 승인합니다.](docs/assets/architecture-ko.svg)

| 상황 | 담당 모델과 역할 |
| --- | --- |
| 해결법이 정해진 저위험 문구·스타일·버그 수정 | Astra가 단독으로 기획합니다. |
| 그 밖의 작업 | Opus 5.5 medium이 Astra와 동시에 독립 기획합니다. 복잡한 작업, 구조 변경, Critical에는 high를 씁니다. |
| 기술적 선택이 남아 구현을 시작할 수 없을 때 | 별도 Architect 세션에서 Opus 5.5 high가 설계 방향과 제약을 정합니다. |
| 일반 비UI 작업 검토 | 사용자에게 해당 Run의 Google Antigravity 전송 승인을 받고 설정을 확인한 경우에만 Neon 4 high를 씁니다. 그 외에는 Sonnet 5.5 high가 맡습니다. |
| UI 검토 | Sonnet 5.5 high가 코드를 검토합니다. |
| Critical 검토 | UI 여부와 관계없이 Sonnet 5.5 high와 Opus 5.5 high가 독립적으로 검토하고 둘 다 승인해야 합니다. |
| 모든 UI 변경 또는 기존 검사로 확인되지 않는 핵심 흐름 | 별도 Sonnet 5.5 high 세션에서 실제 동작을 확인합니다. |

## 구현 모델은 어떻게 정하나요?

![위에서부터 Critical, 복잡한 작업이나 인프라, 단독 기획 대상 순으로 확인하고 나머지 작업에는 Astra medium을 배정합니다.](docs/assets/routing-ko.svg)

결제·정산, 인증·권한, 데이터 손실 위험, 동시성·정합성 문제, 운영에 큰 영향을 주는 변경은 Critical로 분류합니다. 여러 계층을 함께 수정하거나 여러 상태 전이 또는 부분 실패 복구를 다루면 복잡한 작업에 해당합니다.

## 검증 코드는 언제 추가하나요?

**모든 역할에서 신규 테스트·검증 코드는 기본 0개입니다.** 임시 스크립트, mock, fixture, 브라우저 자동화 코드에도 같은 원칙을 적용합니다. 기존 필수 검사는 유지하고, 완료 조건마다 변경 내역 확인, 기존 검사, 직접 실행 중 충분한 방법을 고릅니다.

사용자가 명시적으로 요청하거나 프로젝트 규칙이 요구할 때, 또는 중요한 위험이나 실제 회귀를 기존 방법으로 확인할 수 없을 때만 추가를 검토합니다. Coder가 이유를 한 줄로 설명하고 기존 사례를 먼저 보완합니다. QA는 직접 코드를 작성하지 않습니다. 테스트가 없다는 사실만으로 결함 판정을 내리지 않습니다.

## 작업이 멈추거나 끝났을 때

| 표시 | 의미와 다음 조치 |
| --- | --- |
| `worker_done` | 담당자가 보고를 마쳤습니다. Lead가 결과를 읽고 다음 단계를 정합니다. |
| `FAIL` | 확인된 결함을 모아 담당 Coder에게 돌려보냅니다. QA와 후속 Run을 합쳐 최대 두 차례 수정합니다. |
| `HOLD` | 위험도가 높아졌거나 일부만 저장됐거나 판정이 엇갈린 상태입니다. 변경을 보존하고 사용자 결정을 기다립니다. |
| `BLOCKED` | 필수 역할, 실행 환경 또는 근거가 부족합니다. 원인을 해소한 뒤 해당 단계부터 재개합니다. |
| `accepted: true` | 검토한 변경본이 그대로이고 완료 조건과 필수 검사를 충족했습니다. 필요한 모든 검토와 QA가 통과했으며 남은 문제가 없습니다. |

`flow accept`는 Lead가 대화에 남기는 판정 이름입니다. 터미널에 입력할 필요가 없습니다. 커밋, 푸시, 배포는 자동으로 실행하지 않습니다.

## 기존 버전을 교체할 때

먼저 로컬 Run 목록을 조회합니다. 두 번째 명령의 `ID`를 확인할 Run의 실제 ID로 바꿉니다.

```sh
orca orchestration run-list --environment local --json
orca orchestration run-show --id ID --environment local --json
```

기존 설치본이 필요한 Run이 있거나 상태가 불명확하면 교체를 보류합니다. 진행 중인 Run은 원래 담당자, 작업 공간, 패키지로 이어갑니다.

교체할 수 있다면 기존 폴더를 스킬 검색 경로 밖의 사용하지 않는 위치(예: `~/coding-flow-backups/previous`)로 옮깁니다. 이전 파일과 섞이지 않도록 새 폴더 전체를 복사한 뒤 새 세션을 시작합니다.

[설계와 리뷰 기록](docs/superpowers/specs/2026-12-21-adaptive-planning-design-r2.md) · [그림 모아 보기](docs/assets/coding-flow.html) · [이전 버전 자료](docs/archive.md)
