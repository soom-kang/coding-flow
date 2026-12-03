![coding-flow 이름과 두 작업으로 갈라졌다가 리뷰에서 합쳐지는 경로](docs/assets/coding-flow-title.jpg)

[English](README.md) · [한국어](README.ko.md)

# Coding Flow

Orca에서 Astra에게 코딩 작업을 맡기면 하나의 Run 안에서 작업을 나누고 각 Task에 Codex Worker를 배정합니다. 표준 경로에서는 Opus가 설계하고 Sol이 구현 결과를 리뷰하고 테스트합니다. 최종 리뷰는 새 세션에서 진행합니다.

## 설치와 첫 실행

1. Git과 Node.js 22.20.0 이상이 설치된 환경에서 다음 명령으로 Codex와 Claude Code에 스킬을 전역 설치합니다.

   ```sh
   npx skills add soom-kang/coding-flow --global --skill coding-flow --agent codex claude-code
   ```

   회사 Gemini Web에서 설계와 코드까지 검토하려면 아래처럼 두 스킬을 같은 범위에 설치하세요. 업무용 스킬이 기본 스킬의 실행 정책을 읽습니다.

   ```sh
   npx skills add soom-kang/coding-flow --global --skill coding-flow coding-flow-for-work --agent codex claude-code
   ```

   기본 스킬이 이미 전역 설치되어 있다면 `--skill coding-flow-for-work`만 지정해 업무용을 추가할 수 있습니다. 선택 목록은 `npx skills add soom-kang/coding-flow --list`로 확인하세요.

   이 명령은 기본 브랜치인 `main`에서 설치합니다. 베타에서 정식 버전으로 옮기거나 이후 변경 사항을 받으려면 같은 명령을 다시 실행하세요. 한 프로젝트에서만 사용하려면 해당 디렉터리에서 `--global`을 빼고 실행합니다. 특정 릴리즈를 보관하려면 `coding-flow.zip`과 체크섬 파일을 함께 받으세요. [최신 정식 릴리즈](https://github.com/soom-kang/coding-flow/releases/latest) · [다운로드 검증 방법](docs/validation.md#verify-a-release-download)

2. Orca에서 작업할 프로젝트를 열고 **Codex Astra 6.2** 채팅의 추론 강도를 **`xhigh`**로 설정합니다. 실행에는 Orca의 orchestration 스킬과 CLI, 모델 이용 가능 여부를 확인하는 Python 3, 각 역할에 필요한 모델 접근 권한이 필요합니다.

3. Codex에서는 `$coding-flow`로 요청합니다. 일반 텍스트 명령을 스킬로 연결하도록 설정한 Orca 채팅에서는 `/coding-flow`도 쓸 수 있습니다.

   ```text
   $coding-flow CLI에 빈 라벨을 입력하면 검증 오류를 반환하도록 수정해 주세요.
   정상 라벨은 기존대로 처리하고 두 경우를 CLI로 테스트해 주세요.
   ```

수정 범위가 좁고 원복이 쉬우며 검증 방법이 분명하면 Sol 한 명이 구현과 테스트를 맡고 Astra가 결과를 확인합니다. 기획이나 독립 리뷰를 명시적으로 요청하면 해당 단계도 진행합니다.

업무용은 같은 Orca 채팅에서 `$coding-flow-for-work`로 호출합니다. 로그인된 회사 Chrome에서 설계와 코드를 각각 새 대화로 검토합니다. Chrome 제어가 가능한 데스크톱에서는 질문 제출과 답변 회수가 자동으로 진행됩니다. 직접 제출하는 경우에도 저장된 답변으로 같은 Run을 이어갈 수 있습니다. [업무용 워크플로와 실행 조건](skills/coding-flow-for-work/SKILL.md)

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

### Opus를 사용할 수 없을 때

기획과 최종 독립 리뷰에서는 Opus의 사용량·지출 한도가 소진됐거나 해당 모델을 사용할 수 없다는 근거가 있으면 새 Astra Worker가 같은 추론 강도로 이어받습니다. 한도 정보가 없거나 만료됐으면 Opus로 시작합니다. 이미 시작한 Task에서 모델을 바꾸면 재시도 1회를 사용합니다. 표준 경로는 Sol이 1차 리뷰·테스트를 마쳐야 최종 리뷰로 넘어갑니다. 최종 리뷰어는 앞선 참여자들과 다른 세션에서 코드를 검토합니다. [판정 기준과 복구 절차](skills/coding-flow/references/opus-fallback.md)

## 같은 Run에서 이어가기

Task마다 한 번에 한 명만 코드를 수정합니다. 입력 상태가 같고 수정 범위가 겹치지 않는 작업은 별도 Orca worktree에서 병렬로 진행합니다. 서로 의존하거나 같은 코드를 수정하는 작업, 하나의 폴더를 공유하는 쓰기 작업은 순서대로 진행합니다.

중단한 작업은 원래 Coordinator 채팅에 Run ID를 전달해 재개합니다. 실행 요청에 대한 응답이 유실되면 기존 Dispatch 상태부터 확인합니다. 실패 원인이 해소되고 Worker 종료가 확인되면 Astra는 남은 결과물을 확인한 뒤 같은 Task에서 최대 한 번 자동 재시도합니다. Orca가 Task를 `ready`로 돌려놓으면 새 Dispatch를 시작하고, 재시도 가능한 `failed` 또는 `blocked` Task에는 `--retry-of`를 사용합니다. 필수 모델을 사용할 수 없으면 막힌 단계를 기록합니다. Push와 배포는 대상을 명시해 사용자의 승인을 받습니다.

정식 릴리즈 `v1.0.0`에서 새로 여는 Run에는 실행 정책 2를 적용합니다. 정책 1로 시작한 Run은 원래 Coordinator와 함께 패키지에 포함된 beta.2 정책으로 재개합니다. [기존 Run의 실행 정책](skills/coding-flow/references/v1/entry.md)

이전 `codex-flow` 또는 `roleflow` Run이 진행 중이라면 당시의 스킬 진입점과 역할 파일을 보관하세요. [Task 배정](skills/coding-flow/references/scheduling.md) · [리뷰와 복구](skills/coding-flow/references/review-recovery.md)

[모델 설정](skills/coding-flow/workflow.yaml) · [검증 결과와 범위](docs/validation.md) · [변경 내역](CHANGELOG.md) · [MIT 라이선스](LICENSE)
