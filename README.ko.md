![coding-flow 이름과 두 작업으로 갈라졌다가 리뷰에서 합쳐지는 경로](docs/assets/coding-flow-title.jpg)

[English](README.md) · [한국어](README.ko.md)

# Coding Flow 4.1 · Adaptive Lean Plus

v4.1.0 · Policy 7. 기본 구현 방식은 위임입니다. S/M 실사용 비교는 완료되지 않았습니다. 제한된 환경에서는 시작 전에 [샌드박스 권한](docs/validation.md#sandbox-storage-and-access--2026-12-14)을 확인하세요.

Orca의 Astra 6.3에게 작업을 맡기면 요청 크기를 S·M·L 등급으로 나누고, 등급에 필요한 세션만 띄워 코드를 만들고 검증합니다. 구현은 Codex가 한 세션에서 끝내고, 리뷰는 Claude가 변경분(diff)만 보고 교차 검증합니다.

## 설치와 첫 실행

1. Git과 Node.js 22.20.0 이상이 설치된 환경에서 이 checkout의 루트로 이동해 Codex와 Claude Code에 스킬을 전역 설치합니다.

   ```sh
   npx skills add ./skills --global --skill coding-flow --agent codex claude-code
   ```

   한 프로젝트에서만 사용하려면 대상 프로젝트에서 `--global`을 빼고 실행합니다. 파일로 설치할 때는 같은 릴리스의 번들과 체크섬 manifest를 사용하세요. [다운로드 검증 방법](docs/validation.md#verify-a-release-download)

2. Orca에서 작업할 프로젝트를 열고 **Codex Astra 6.3**(`gpt-6.3-astra`) 채팅의 추론 강도를 **`high`**로 설정합니다. `xhigh`도 허용하지만 토큰을 더 씁니다. 실행에는 Orca의 orchestration 스킬과 CLI, Python 3.10+, 각 역할에 필요한 모델 접근 권한이 필요합니다.

3. Codex에서는 `$coding-flow`로 요청합니다. 일반 텍스트 명령을 스킬로 연결하도록 설정한 Orca 채팅에서는 `/coding-flow`도 쓸 수 있습니다.

   ```text
   $coding-flow CLI에 빈 라벨을 입력하면 검증 오류를 반환하도록 수정해 주세요.
   정상 라벨은 기존대로 처리하고 두 경우를 CLI로 테스트해 주세요.
   ```

## 실행 정책

실제 호스트의 진입 지침과 모델이 일치해야 새 Run을 시작합니다. 충돌하면 HOLD합니다. Conductor는 Astra 6.3 high를 기본으로 사용합니다. 배정은 [workflow.yaml](skills/coding-flow/workflow.yaml)에서 확인하세요.

| 등급 | 조건 | 실험을 끈 기본 경로 |
| --- | --- | --- |
| S | 저위험 수정, 단일 범위, 3개 파일 이하, 기존 검사로 충분 | Sol medium 구현 후 검사 |
| M | 기능 추가, 새 테스트 파일, 화면 변경, 검증 공백 | Sol high 구현 후 Sonnet high 독립 리뷰와 필요한 Playwright QA |
| L | 여러 범위, 복잡한 계약, 미결 설계 | Sol high 구현 후 Sonnet high 리뷰. 기술 선택이 구현을 막을 때만 Opus high 설계 |
| Critical (L) | 권한·결제·데이터 손실·동시성 등 | Astra xhigh 구현 후 Sonnet high와 Opus high 독립 리뷰 |

기본 경로는 구현을 위임합니다. [단일 사용자 로컬 실험](skills/coding-flow/references/inline.md)에서만 Astra Conductor가 S 또는 M을 직접 구현할 수 있습니다. 두 옵션은 기본 OFF입니다. 검사 기준을 변경하면 M 이상으로 검토하고, M의 독립 리뷰와 필요한 화면 QA를 유지합니다. 위험이 커지면 쓰기를 중단하고 다시 분류합니다. 기존 작업 트리를 기준으로 변경을 분리하고 작성자 해제 후 후보를 고정합니다. 같은 지문의 검사, 독립 리뷰, QA, 승인 근거를 확인하고 수용합니다. 수정은 최대 두 회입니다.

## 사용과 검증

Git 메타데이터가 읽기 전용이면 [작업 트리 밖의 전용 증거 경로](docs/validation.md#sandbox-storage-and-access--2026-12-14)를 지정하고 시작 전에 실제 실행 권한으로 `flow preflight`를 확인하세요.

[Conductor 명령](skills/coding-flow/references/conductor.md)으로 Run을 시작하고 `next`로 다음 행동을 조회합니다. 실제 신원·권한·해제는 Orca 원본에서 확인하세요. 로컬 CLI는 입력한 기록의 일관성을 검사합니다. 승인 없이 외부 전송, commit, push, 배포를 하지 않습니다.

[계측](skills/coding-flow/references/metrics.md)은 직접 제공한 관측값을 로컬에서 집계합니다. [검증 기록](docs/validation.md)에 비교 범위와 한계를 정리했습니다. [기존 Run](skills/coding-flow/references/legacy.md)은 기존 owner와 workspace를 유지합니다. Policy 6에는 검증된 v4.0.1 보호 패치가 필요합니다.

[SKILL.md](skills/coding-flow/SKILL.md) · [모델 설정](skills/coding-flow/workflow.yaml) · [Conductor 루프](skills/coding-flow/references/conductor.md) · [워커 패킷](skills/coding-flow/references/packets.md) · [리뷰와 QA](skills/coding-flow/references/review-qa.md) · [검증 결과와 범위](docs/validation.md) · [변경 내역](CHANGELOG.md) · [MIT 라이선스](LICENSE)
