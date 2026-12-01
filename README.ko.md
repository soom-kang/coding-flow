![coding-flow 이름과 두 작업으로 갈라졌다가 리뷰에서 합쳐지는 경로](docs/assets/coding-flow-title.jpg)

[English](README.md) · [한국어](README.ko.md)

# Coding Flow

Orca에서 Astra에게 코딩 작업을 맡기면 하나의 Run 안에서 작업을 나누고 각 Task의 구현자를 배정합니다. 설계와 독립 검토가 필요한 변경은 Opus가 먼저 설계하고, 새 Opus 세션이 통합된 코드를 검토합니다.

## 설치하고 첫 작업 실행하기

1. Git과 Node.js 22.20.0 이상이 설치된 환경에서 아래 명령을 실행하면 Codex와 Claude Code에 Coding Flow beta.2를 전역 설치합니다. 이전 베타를 전역 설치한 경우에도 같은 명령으로 업데이트합니다.

   ```sh
   npx skills@1.7.2 add https://github.com/soom-kang/coding-flow/tree/v0.1.0-beta.2 --global --skill coding-flow --agent codex claude-code --copy
   ```

   한 프로젝트에서만 쓰려면 해당 디렉터리에서 `--global`을 빼고 실행합니다. 수동으로 설치하려면 [릴리즈의 ZIP](https://github.com/soom-kang/coding-flow/releases/tag/v0.1.0-beta.2)을 풀고 안쪽의 `coding-flow/`를 `~/.agents/skills/`에 복사합니다. Claude Code에서도 같은 스킬을 읽을 수 있도록 `~/.claude/skills/`에 연결하거나 복사합니다.

2. Orca에서 작업할 프로젝트를 열고 **Codex Astra 6.2** 채팅의 추론 강도를 **`xhigh`**로 설정합니다. Orca의 orchestration 스킬과 CLI, 아래 표의 모델과 추론 강도를 사용할 수 있는 계정이 필요합니다. 계정과 승인 설정은 사용 중인 환경을 따릅니다.

3. Codex에서는 `$coding-flow`로 요청합니다. 일반 텍스트 명령을 스킬로 연결하도록 설정한 Orca 채팅에서는 `/coding-flow`도 쓸 수 있습니다.

   ```text
   $coding-flow CLI에 빈 라벨을 입력하면 검증 오류를 반환하도록 수정해 주세요.
   정상 라벨은 기존대로 처리하고 두 경우를 CLI로 테스트해 주세요.
   ```

수정 범위가 좁고 원복이 쉬우며 검증 방법이 분명하면 Sol 한 명이 구현과 테스트를 맡고 Astra가 결과를 확인합니다. 기획이나 독립 리뷰를 명시적으로 요청하면 해당 단계도 진행합니다.

## 단계별 역할

| 단계 | 모델과 추론 강도 | 담당 업무 |
| --- | --- | --- |
| Run 관리 | Codex Astra 6.2 · xhigh | Run을 소유하고 Task 배정, 재시도와 결과 인수를 결정합니다. |
| 사전 조사 | Codex Sol 6.2 · high | 영향을 받는 코드, 기존 동작과 테스트 경로를 찾습니다. |
| 기획·설계 | Claude Opus 5.5 · high 또는 xhigh | 설계안과 수용 기준을 제시합니다. |
| 기획 검증 | Astra Coordinator · xhigh | 설계, 의존 관계, 수정할 파일 범위를 확인한 뒤 구현자를 배정합니다. |
| 구현 | Codex Sol 6.2 · medium/high/xhigh 또는 Codex Astra 6.2 · xhigh | 일반 작업은 Sol이 맡고, 동시성 처리나 여러 시스템의 계약이 얽힌 고난도 작업은 Astra가 맡습니다. |
| 1차 리뷰 | 새 Codex Sol 6.2 · xhigh | 통합된 코드를 검토하고 테스트를 실행합니다. |
| 최종 독립 리뷰 | 새 Claude Opus 5.5 · high 또는 xhigh | 기획과 별도의 세션에서 원본 요구사항, 수용 기준, 검토 대상 코드가 일치하는지 확인합니다. |
| 리뷰 반영 | Astra가 배정한 Codex Worker | 수정과 재검증을 마치고 어느 버전까지 검토했는지 기록합니다. |

## 같은 Run에서 이어가기

Task마다 한 번에 한 명만 코드를 수정합니다. 입력 상태가 같고 수정 범위가 겹치지 않는 작업은 별도 Orca worktree에서 병렬로 진행합니다. 서로 의존하거나 같은 코드를 수정하는 작업, 하나의 폴더를 공유하는 쓰기 작업은 순서대로 진행합니다.

중단한 작업은 원래 Coordinator 채팅에 Run ID를 전달해 재개합니다. 실행 요청에 대한 응답이 유실되면 기존 Dispatch 상태부터 확인합니다. 실패 원인이 해소되고 Worker 종료가 확인되면 Astra는 남은 결과물을 확인한 뒤 같은 Task에서 최대 한 번 자동 재시도합니다. Orca가 Task를 `ready`로 돌려놓으면 새 Dispatch를 시작하고, 재시도 가능한 `failed` 또는 `blocked` Task에는 `--retry-of`를 사용합니다. 필수 모델을 사용할 수 없으면 막힌 단계를 기록합니다. Push와 배포는 대상을 명시해 사용자의 승인을 받습니다.

이전 `codex-flow` 또는 `roleflow` Run이 진행 중이라면 당시의 스킬 진입점과 역할 파일을 보관하세요. 이번 패키지에는 현재 워크플로우가 들어 있습니다. [Task 배정](skills/coding-flow/references/scheduling.md) · [리뷰와 복구](skills/coding-flow/references/review-recovery.md)

[모델 설정](skills/coding-flow/workflow.yaml) · [검증 결과와 범위](docs/validation.md) · [변경 내역](CHANGELOG.md) · [MIT 라이선스](LICENSE)
