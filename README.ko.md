![coding-flow 이름과 두 작업으로 갈라졌다가 리뷰에서 합쳐지는 경로](docs/assets/coding-flow-title.jpg)

[English](README.md) · [한국어](README.ko.md)

# Coding Flow

Orca의 Astra 6.3에게 작업을 맡기면 요청 크기를 S·M·L 등급으로 나누고, 등급에 필요한 세션만 띄워 코드를 만들고 검증합니다. 구현은 Codex가 한 세션에서 끝내고, 리뷰는 Claude가 변경분(diff)만 보고 교차 검증합니다.

## 설치와 첫 실행

1. Git과 Node.js 22.20.0 이상이 설치된 환경에서 이 checkout의 루트로 이동해 Codex와 Claude Code에 스킬을 전역 설치합니다.

   ```sh
   npx skills add ./skills --global --skill coding-flow --agent codex claude-code
   ```

   한 프로젝트에서만 사용하려면 대상 프로젝트에서 `--global`을 빼고 실행합니다. 파일로 설치할 때는 같은 릴리스의 번들과 체크섬 manifest를 사용하세요. [다운로드 검증 방법](docs/validation.md#verify-a-release-download)

2. Orca에서 작업할 프로젝트를 열고 **Codex Astra 6.3**(`gpt-6.3-astra`) 채팅의 추론 강도를 **`high`**로 설정합니다. `xhigh`도 허용하지만 토큰을 더 씁니다. 실행에는 Orca의 orchestration 스킬과 CLI, Python 3, 각 역할에 필요한 모델 접근 권한이 필요합니다.

3. Codex에서는 `$coding-flow`로 요청합니다. 일반 텍스트 명령을 스킬로 연결하도록 설정한 Orca 채팅에서는 `/coding-flow`도 쓸 수 있습니다.

   ```text
   $coding-flow CLI에 빈 라벨을 입력하면 검증 오류를 반환하도록 수정해 주세요.
   정상 라벨은 기존대로 처리하고 두 경우를 CLI로 테스트해 주세요.
   ```

## 등급별 흐름

| 등급 | 기준 | 흐름 | LLM 세션 |
| --- | --- | --- | --- |
| S | 해결 방법이 분명하고, 쓰기 범위가 하나이며, 기존 테스트로 확인 가능 | Sol medium이 구현·테스트하고 Astra가 체크 결과로 수용 | 1 |
| M | 기능 하나, 새 테스트, 브라우저 동작 변경 | Sol high 구현 → Sonnet high diff 리뷰(브라우저 변경 시 Playwright 확인) | 2 |
| L | 쓰기 범위가 여럿이거나 설계가 불분명하거나 위험 유형 | Opus high 설계(범위가 여럿이거나 설계가 불분명할 때만) → 병렬 구현 → 통합 → Sonnet 리뷰 | 3 이상 |

구조 리팩터링, 인증·결제·권한, Kubernetes 운영, 데이터 마이그레이션, 동시성 변경은 항상 L입니다. 이 경우 구현은 Astra 6.3 xhigh가 맡고, Astra 6.3 high(Astra가 작성했다면 Opus high)가 두 번째 리뷰를 합니다.

리뷰 지적은 같은 빌드 세션으로 돌려보내 고치고, 재리뷰는 바뀐 부분만 봅니다. 수정은 2회까지 진행하고, 그 뒤에는 사용자에게 묻습니다. 문서는 사용자가 요청할 때만 Sol medium이 작성하며, 한국어에는 `write-me`를 적용합니다. 어떤 역할에도 `max`, `ultra`, `persistent` 추론 강도는 쓰지 않습니다.

## 토큰을 줄이는 방식

- **판단만 모델에 맡깁니다.** [`scripts/flow.py`](skills/coding-flow/scripts/flow.py)가 Run 상태를 기록하고, 등급 하한과 역할별 모델 배정을 계산하고, 워커 패킷을 만들고, 체크를 실행하고, 후보 지문을 남기고, 수용 조건을 확인합니다. Astra는 그 결과를 읽고 등급과 수용만 판단합니다.
- **저장소 탐색은 한 번만 합니다.** `flow.py context`가 목표·수용 기준·체크 명령·지침 파일·저장소 지도를 담은 Context pack을 만들고, 모든 워커가 이 파일을 먼저 읽습니다.
- **리뷰는 diff만 봅니다.** `flow.py candidate`가 Git tree 해시를 지문으로 삼아 `candidate.diff`와 수정 라운드의 `delta.diff`를 만듭니다. 실제 index는 건드리지 않습니다.

Run 기록과 증거 파일은 `.git/coding-flow/runs/<run>/`에 저장되어 코드 후보에 섞이지 않습니다.

## 지켜야 할 규칙

Task마다 한 번에 한 명만 코드를 수정합니다. 병렬 쓰기는 별도 Orca worktree와 겹치지 않는 쓰기 범위에서만 합니다. 동시에 실행하는 워커는 3개까지이고, Task마다 자동 재시도는 한 번입니다. 다른 제공자에게 코드를 보내려면 해당 데이터와 목적지에 대한 승인이 Run에 기록되어 있어야 합니다. 로컬 수정과 테스트는 commit·push·배포 권한이 아닙니다. Push와 배포는 대상을 명시해 사용자의 승인을 받습니다.

## 기존 Run 재개

4.0.0에는 policy 6만 들어 있습니다. policy 1~5로 기록된 Run은 그 Run을 만든 패키지 태그를 해당 프로젝트에만 설치해 마무리합니다. [기존 Run 재개 방법](skills/coding-flow/references/legacy.md)

[SKILL.md](skills/coding-flow/SKILL.md) · [모델 설정](skills/coding-flow/workflow.yaml) · [Conductor 루프](skills/coding-flow/references/conductor.md) · [워커 패킷](skills/coding-flow/references/packets.md) · [리뷰와 QA](skills/coding-flow/references/review-qa.md) · [설계 제안](docs/proposals/coding-flow-lean/README.md) · [검증 결과와 범위](docs/validation.md) · [변경 내역](CHANGELOG.md) · [MIT 라이선스](LICENSE)
