# ![Coding Flow](docs/assets/coding-flow-title-v5.png)

[English](README.md) · [전체 문서](README.md#document-index) · [실행 규칙](skills/coding-flow/SKILL.md) · [아키텍처](docs/assets/coding-flow.html#ko) · [변경 이력](CHANGELOG.md)

Coding Flow는 Orca의 로컬 Git 작업 트리에서 기획, 구현, 검토를 서로 다른 세션에 맡깁니다. 기획 책임자(Lead)는 처음 요청을 받은 대화에 변경 내용과 검증 결과, 아직 확인하지 못한 사항을 정리합니다.

**v5.0.1**에서는 Claude 모델을 Opus 5.6과 Sonnet 5.6으로 교체했습니다. 역할별 배정 기준과 effort는 그대로입니다. Orca가 `adaptive-planning-v1` 정책에 따라 작업을 배정하고 Lead가 대화에 판정을 기록합니다. 별도 Python 실행기가 규칙을 강제하지는 않습니다.

## 처음 시작할 때

1. [coding-flow 폴더](skills/coding-flow)를 `~/.agents/skills/` 아래에 복사합니다. 이미 설치했다면 [교체 절차](#기존-버전을-교체할-때)를 먼저 따릅니다.
2. Orca에서 작업할 Git 프로젝트를 엽니다. `orca-cli`와 `orchestration` 스킬, Codex와 Claude를 사용할 수 있는지 확인합니다. 해당 작업 공간의 모델 목록에 `claude-opus-5-6`과 `claude-sonnet-5-6`이 있는지도 확인합니다.
3. Lead로 GPT-6.3 Astra **high**를 선택합니다. 기존 **xhigh** 세션도 사용할 수 있습니다.
4. 원하는 결과와 변경하지 않을 범위를 함께 적습니다.

> $coding-flow 주문 목록에 상태 필터를 추가해 주세요. 새로고침해도 선택을 유지하고 기존 API는 그대로 두세요.

이 요청에서는 Astra와 Opus 5.6이 각각 기획안을 만듭니다. Lead가 두 안을 종합하면 Coder가 구현합니다. Sonnet 5.6은 두 세션에서 각각 코드 검토와 QA를 맡습니다. QA 세션에서는 브라우저에서 주문 상태를 선택하고 페이지를 새로고침해 선택한 상태가 유지되는지 확인합니다.

버튼 문구만 바꾸는 저위험 작업이고 새 문구도 정해져 있다면 Lead가 혼자 기획합니다. 이때도 화면을 변경하므로 독립 검토와 QA를 모두 거칩니다. 명령어 사용법만 물어보면 작업이 시작되지 않습니다.

## 단계별 모델과 effort

![Coding Flow v5.0.1. Lead가 기획을 확정하면 Coder가 구현합니다. 독립 검토와 필요한 QA를 거쳐 Lead가 승인합니다. 결함이 확인되면 최대 두 차례 수정합니다.](docs/assets/architecture-ko.svg)

[그림 크게 보기](docs/assets/architecture-ko.svg) · [한국어·영어 HTML](docs/assets/coding-flow.html#ko) · [Coder 선택 순서](docs/assets/routing-ko.svg)

### 기획과 검토에 누가 참여하나요?

| 역할 | 배정 조건 | 모델 | effort |
| --- | --- | --- | --- |
| Lead | 범위 결정, 기획, 작업 배정, 최종 승인 | GPT-6.3 Astra | `high`, 기존 `xhigh` 세션도 허용 |
| Planner Partner | 해법이 정해진 저위험 문구·스타일·버그 수정을 제외한 모든 작업 | Claude Opus 5.6 | 기본 `medium`, 복잡한 작업·구조 변경·Critical은 `high` |
| Architect | 기획 후에도 기술적인 결정이 남아 구현을 시작할 수 없을 때 | Claude Opus 5.6 | `high` |
| Reviewer | 모든 Critical 작업에서 두 검토자 모두 승인 | Claude Sonnet 5.6 + Claude Opus 5.6 | 각각 `high` |
| Reviewer | 그 밖의 UI 변경 | Claude Sonnet 5.6 | `high` |
| Reviewer | Critical이 아닌 작업 중 UI 변경이 없는 경우 | Gemini 4 Neon 또는 Claude Sonnet 5.6 | `high` |
| QA | 모든 UI 변경 또는 기존 검사로 확인하지 못한 핵심 사용자 흐름이나 시스템 간 연동 | 별도 세션의 Claude Sonnet 5.6 | `high` |

**Critical에 해당하는 UI 변경은 세 세션에서 모두 통과해야 합니다.** Sonnet과 Opus가 각각 코드를 검토하고, 별도 Sonnet 세션이 QA를 맡습니다. 세 세션은 같은 변경본을 확인합니다.

Gemini를 쓰려면 사용자가 Google Antigravity(AGY)에 데이터를 전송하고 작업 공간을 공개하는 데 명시적으로 동의해야 합니다. Run을 만들 때 이 승인을 기록하고 실행 전에 설정을 확인합니다. 승인이 없거나 설정을 확인할 수 없거나 Neon을 사용할 수 없으면 데이터를 보내기 전에 Sonnet을 선택합니다.

### 구현 모델은 어떻게 정하나요?

코드는 Coder만 작성합니다. 아래 표를 위에서부터 읽고 처음으로 맞는 조건을 적용합니다.

| 순서 | 조건 | 모델 | effort |
| --- | --- | --- | --- |
| 1 | Critical | GPT-6.3 Astra | `xhigh` |
| 2 | 복잡한 작업 또는 인프라 작업 | GPT-6.3 Astra | `high` |
| 3 | Lead가 단독으로 기획한 작업 | GPT-6.2 Sol | `medium` |
| 4 | 나머지 작업 | GPT-6.3 Astra | `medium` |

결제·정산, 인증·권한, 데이터 손실 위험, 동시성·무결성 문제, 운영에 큰 영향을 주는 변경은 Critical로 분류합니다. 여러 계층을 함께 수정하거나 여러 상태 전이 또는 부분 실패 복구를 다루면 복잡한 작업에 해당합니다.

## 검증 코드는 언제 추가하나요?

**기본적으로 테스트나 검증 코드를 새로 작성하지 않습니다.** 이 원칙은 모든 역할에 적용하며 임시 스크립트, mock, fixture, 브라우저 자동화 코드도 포함합니다. 기존 필수 검사는 유지하고, 완료 조건마다 변경 내역 확인, 기존 검사, 직접 실행 중 충분한 방법을 고릅니다.

사용자가 명시적으로 요청하거나 프로젝트 규칙이 요구할 때, 또는 중요한 위험이나 실제 회귀를 기존 방법으로 확인할 수 없을 때만 추가를 검토합니다. Coder가 이유를 한 줄로 설명하고 기존 사례를 먼저 보완합니다. QA는 직접 코드를 작성하지 않습니다. 테스트가 없다는 사실만으로 결함 판정을 내리지 않습니다.

## 작업이 멈추거나 끝났을 때

| 표시 | 의미와 다음 조치 |
| --- | --- |
| `worker_done` | 담당자가 보고를 마쳤습니다. Lead가 결과를 읽고 다음 단계를 정합니다. |
| `FAIL` | 확인된 결함을 모아 담당 Coder에게 돌려보냅니다. 수정할 때마다 변경본을 다시 고정하고 필수 판정을 모두 새로 받습니다. QA와 후속 Run을 합쳐 최대 두 차례 수정할 수 있습니다. |
| `HOLD` | 위험도가 높아지거나 변경의 일부만 저장됐을 때, 이견이 풀리지 않거나 수정 횟수를 모두 썼을 때 작업을 멈춥니다. 변경을 보존하고 사용자 결정을 기다립니다. |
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

교체할 수 있다면 기존 폴더를 스킬 검색 경로 밖의 빈 위치로 옮깁니다. 예를 들어 `~/coding-flow-backups/previous`를 사용할 수 있습니다. 이전 파일과 섞이지 않도록 새 폴더 전체를 복사한 뒤 새 세션을 시작합니다.

[v5.0.1 설계안](docs/superpowers/specs/2026-12-22-claude-5-6-design.md) · [구현 계획](docs/superpowers/plans/2026-12-22-claude-5-6.md) · [이전 버전 자료](docs/archive.md)
