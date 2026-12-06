![coding-flow 이름과 두 작업으로 갈라졌다가 리뷰에서 합쳐지는 경로](docs/assets/coding-flow-title.jpg)

[English](README.md) · [한국어](README.ko.md)

# Coding Flow

Orca의 Astra에게 작업을 맡기면 Task 성격에 맞춰 모델을 배정하고, 통합한 코드를 검증한 뒤 같은 채팅에서 코드와 문서를 전달합니다. 기본 스킬은 로컬에서 실행하며, 업무용에는 회사 Gemini Web 단계가 추가됩니다.

## 설치와 첫 실행

1. Git과 Node.js 22.20.0 이상이 설치된 환경에서 다음 명령으로 Codex와 Claude Code에 스킬을 전역 설치합니다.

   ```sh
   npx skills add soom-kang/coding-flow --global --skill coding-flow --agent codex claude-code
   ```

   회사 Gemini Web에서 설계 검토, Neon 프런트엔드 작성, 코드 교차 검토를 진행하려면 두 스킬을 같은 범위에 설치하세요.

   ```sh
   npx skills add soom-kang/coding-flow --global --skill coding-flow coding-flow-for-work --agent codex claude-code
   ```

   새 업무용 Run을 시작할 때는 두 스킬을 같은 리비전에서 설치하세요. 업무용 진입점은 Run을 열기 전에 같은 설치 범위의 기본 정책을 확인합니다. 선택 목록은 `npx skills add soom-kang/coding-flow --list`로 확인하세요.

   이 명령은 기본 브랜치인 `main`에서 설치합니다. 기본 스킬을 이번 버전으로 고정하려면 `soom-kang/coding-flow@v2.1.0`을 지정하세요. 한 프로젝트에서만 사용하려면 해당 디렉터리에서 `--global`을 빼고 실행합니다. 파일로 설치할 때는 최신 릴리스에서 `coding-flow.zip`과 `package-manifest.json`을 받으세요. 업무용 번들은 [v2.0.0 릴리스](https://github.com/soom-kang/coding-flow/releases/tag/v2.0.0)에서 받을 수 있습니다. [최신 정식 릴리스](https://github.com/soom-kang/coding-flow/releases/latest) · [다운로드 검증 방법](docs/validation.md#verify-a-release-download)

2. Orca에서 작업할 프로젝트를 열고 **Codex Astra 6.2** 채팅의 추론 강도를 **`xhigh`**로 설정합니다. 실행에는 Orca의 orchestration 스킬과 CLI, 모델 이용 가능 여부를 확인하는 Python 3, 각 역할에 필요한 모델 접근 권한이 필요합니다.

3. Codex에서는 `$coding-flow`로 요청합니다. 일반 텍스트 명령을 스킬로 연결하도록 설정한 Orca 채팅에서는 `/coding-flow`도 쓸 수 있습니다.

   ```text
   $coding-flow CLI에 빈 라벨을 입력하면 검증 오류를 반환하도록 수정해 주세요.
   정상 라벨은 기존대로 처리하고 두 경우를 CLI로 테스트해 주세요.
   ```

범위가 좁고 해결 방법이 분명하면 Astra가 계획을 바로 확정할 수 있습니다. 해당하는 구현, 코드 리뷰, 브라우저 테스트와 딜리버리는 이어서 진행합니다.

업무용은 `$coding-flow-for-work`로 호출합니다. 회사 Chrome의 별도 대화에서 설계 검토, 프런트엔드 작성, 코드 교차 검토를 진행합니다. 그중 프런트엔드 작성은 화면을 수정할 때 실행하며, Sol이 결과를 Orca 작업공간에 반영합니다. [업무용 워크플로](skills/coding-flow-for-work/SKILL.md)

브라우저를 제어할 수 있는 데스크톱 세션을 로그인된 회사 Chrome 프로필에 연결해 두면 질문 준비·전송, 완료 응답 확인, Orca 전달을 이어서 처리할 수 있습니다. v2.0.0 검증에서는 필요한 답변을 받기 위해 사용자가 직접 전송 버튼을 눌렀습니다. 생성이 지연되거나 초안으로 돌아오면 기존 대화부터 확인하고, 필요한 경우 전송 단계만 사용자에게 넘깁니다. [Gemini Web 실행 절차](skills/coding-flow-for-work/references/web-review.md)

## 단계별 역할

| 단계 | 모델과 추론 강도 | 담당 업무 |
| --- | --- | --- |
| Run 운영·기술 인수 | Codex Astra 6.2 · xhigh | Task를 배정하고 검증된 코드 후보를 인수합니다. |
| 기획·아키텍처 | Claude Opus 5.5 · high 또는 xhigh | 계약과 수용 기준을 정합니다. 이용 불가가 확인되면 같은 추론 강도의 새 Astra가 설계를 맡습니다. |
| UI/UX | Codex Astra · 가변 | 화면이 바뀔 때 동작과 상태, 접근성 요건을 정합니다. |
| 구현 | Sol xhigh / Astra xhigh | Sol은 일반 기능과 정형 Kubernetes 변경을 맡고, Astra는 구조적 리팩터링과 복잡한 Kubernetes 변경을 맡습니다. |
| 테스트 코드 | Sol high | 필요한 테스트를 추가하거나 수정합니다. |
| 독립 리뷰 | 새 Astra xhigh | 확정한 통합 코드 후보를 검토합니다. |
| Browser QA | 새 Sonnet 5.5 high · Playwright CLI | 브라우저 동작이 달라진 경우 고정 후보를 실제 앱에서 확인합니다. 이용 불가가 확인되면 같은 QA Task에서 새 GPT-6.1 Sol high로 전환할 수 있습니다. |
| 최종 문서 | Sol medium | 최종 문서를 작성하거나 갱신합니다. 한국어에는 `write-me`를 적용합니다. |

[Task 배정](skills/coding-flow/references/task-routing.md) · [브라우저 테스트](skills/coding-flow/references/browser-test.md) · [최종 문서](skills/coding-flow/references/delivery-v3.md)

Browser QA에는 Orca 실행 호스트에서 승인된 로컬 Playwright CLI와 브라우저를 사용합니다. QA를 배정하기 전에 버전과 실행 권한을 확인하세요. 프로젝트에 필요한 명령을 지원하는 CLI가 있으면 그대로 사용할 수 있습니다. 모델은 기존 Claude Code 또는 Codex 구독을 사용합니다. Standard가 기본이며, 현재 작업 프롬프트에서 명시적으로 요청하고 구독과 실행 환경이 지원할 때만 Fast를 적용합니다.

## 같은 Run에서 이어가기

Task마다 한 번에 한 명만 코드를 수정합니다. 입력 상태가 같고 수정 범위가 겹치지 않는 작업은 별도 Orca worktree에서 병렬로 진행합니다. 서로 의존하거나 같은 코드를 수정하는 작업, 하나의 폴더를 공유하는 쓰기 작업은 순서대로 진행합니다.

중단한 작업은 원래 Coordinator 채팅에 Run ID를 전달해 재개합니다. 실행 요청에 대한 응답이 유실되면 기존 Dispatch 상태부터 확인합니다. 실패 원인이 해소되고 Worker 종료가 확인되면 Astra는 남은 결과물을 확인한 뒤 같은 Task에서 최대 한 번 자동 재시도합니다. Orca가 Task를 `ready`로 돌려놓으면 새 Dispatch를 시작하고, 재시도 가능한 `failed` 또는 `blocked` Task에는 `--retry-of`를 사용합니다. 필수 모델을 사용할 수 없으면 막힌 단계를 기록합니다. Push와 배포는 대상을 명시해 사용자의 승인을 받습니다.

현재 소스에서 시작하는 새 Run에는 정책 4를 적용합니다. 기존 Run은 원래 Coordinator와 작업공간에서 [정책 1](skills/coding-flow/references/v1/entry.md), [정책 2](skills/coding-flow/references/v2/entry.md), [정책 3](skills/coding-flow/references/v3/entry.md) 중 기록된 버전으로 재개합니다. 정책 3의 기존 브라우저 절차는 번들된 참조에서 확인할 수 있습니다. 정책 3의 마지막 기본형 공개 버전은 `v2.0.1`입니다.

이전 `codex-flow` 또는 `roleflow` Run이 진행 중이라면 당시의 스킬 진입점과 역할 파일을 보관하세요. [Task 배정](skills/coding-flow/references/scheduling.md) · [리뷰와 복구](skills/coding-flow/references/review-recovery.md)

[모델 설정](skills/coding-flow/workflow.yaml) · [검증 결과와 범위](docs/validation.md) · [변경 내역](CHANGELOG.md) · [MIT 라이선스](LICENSE)
