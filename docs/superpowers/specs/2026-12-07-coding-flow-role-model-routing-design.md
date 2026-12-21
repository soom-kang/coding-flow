# Coding Flow 역할별 모델 배정 개선 설계

> 이전 버전 기록입니다. [현재 사용법](../../../README.ko.md) · [자료 목록](../../archive.md)

2026-12-07 KST · Policy 5 역할별 추천과 Balanced 배정 · 기준 checkout `851249e`

## 목표와 현재 상태

작업 종류별로 필요한 모델과 effort를 추천하고, 기존 Orca 실행·검증 기록과 대조한다. Coordinator가 검증 명령의 결과와 동결 후보의 증거를 바탕으로 최종 수락한다. 신규 추천을 실제 배정으로 전환하는 단계에는 역할별 품질·자원 검증과 별도의 정책 변경이 필요하다.

- 변경 전 일반 구현의 실제 배정은 Sol xhigh였고, Shadow에서 R1/R2/R3를 각각 medium/high/xhigh로 추천했다. 설계와 Browser QA의 provider 거절은 각각 기존 전용 helper가 처리한다. 독립 리뷰의 실제 배정은 fresh Astra xhigh다. 변경 전 회귀 테스트 69개가 통과했다. [현재 역할 설정](https://github.com/soom-kang/coding-flow/blob/d7f3b9b7191cf114de5d476be79b8441fbc75c11/skills/coding-flow/workflow.yaml) · [라우터](https://github.com/soom-kang/coding-flow/blob/b41321b5a282d3fbd9a2d4690f29fc29b1a91a34/skills/coding-flow/scripts/adaptive_route.py)
- 로컬 Orca 카탈로그의 probe에서 Sol 6.2, Astra 6.2, Terra 6.1, Luna 6, Opus 5.5, Sonnet 5.5, Haiku 5.5를 확인했다. 아래에 제안한 cloud effort는 카탈로그에 나타난다. 이는 실행 계정의 사용량, 데이터 전송 승인, 역할별 품질을 입증하지 않는다. [OpenAI 모델 선택](https://developers.openai.com/api/docs/guides/model-selection) · [Claude Code 모델 설정](https://code.claude.com/docs/en/model-config)
- Ollama 인벤토리에 `qwen3.5:4b-mlx`와 `mimo-v2.6:9b`가 설치되어 있었다. Gemma 태그는 발견되지 않았다. Chrome 실행 상태에서 Qwen의 로그 사실 정확도는 14/15였다. 문서 사실 정확도는 10/15였고 새벽 시각을 오후로 바꾸는 오류가 있었다. MiMo는 8K·4K·2K에서 모두 압력 경고로 중단됐다. [기기 검증 기록](https://github.com/soom-kang/coding-flow/blob/b587dc4b33b524bcb7a0413da4e23a44aaf73888/docs/validation.md#expanded-korean-sample-with-chrome-running)

## 접근 방식

| 적용 방식 | 효과와 운영 조건 |
| --- | --- |
| **신규 Run의 Shadow 추천표를 확장하고 현행 배정을 비교 기준으로 유지 (권장)** | 작업별 추천, 정확한 모델 ID와 이유를 검증할 수 있다. Native 배정 전환 전에도 후보별 품질을 비교할 근거가 남는다. |
| 검증된 cloud 행을 즉시 새 Run의 실제 배정에 적용 | 모델 사용 패턴이 즉시 바뀐다. UI/UX, 실행형 테스트, 독립 리뷰, 문서화에 대한 새 provider·effort 조합과 데이터 권한을 먼저 재검증해야 한다. |

첫 방식으로 Shadow를 검증한 뒤 별도 승인으로 신규 Run의 기본 모드를 `balanced`로 적용했다. Coordinator는 실행 전에 capability, 적용 모드와 승인 범위를 확인한다. 자동 Ollama 추론은 비활성이다.

## 추천표

`medium/high`처럼 두 effort가 제시된 행은 아래 조건으로 하나를 선택한다. Coordinator가 분류를 승인한다. 구현에서는 구조·권한·운영 영향 또는 R4가 있으면 Astra xhigh가 최우선이다. 기존 baseline 입력이 R4와 normal을 동시에 주장하는 경우에는 기존 충돌 보류를 적용한다. R3에 해당하는 구현은 단일 함수처럼 보이더라도 Sol xhigh를 하한으로 삼으며 difficult는 Astra xhigh를 유지한다. 새 작업 유형이 없으면 기존 추천으로 돌아간다. 인정 가능한 위험 수준을 확인할 수 없으면 기존 실제 배정은 native 절차로 남기고 추천은 보류한다.

### 설계, UI/UX, 구현

| 작업 | Shadow 추천 또는 처분 |
| --- | --- |
| 제한된 단순 변경 | Coordinator가 설계를 인라인으로 확인 |
| 일반·복잡한 설계 | Opus 5.5 high·xhigh. 기존 helper가 확인한 사용량 거절 뒤 fresh Astra의 동일 effort |
| 관련 파일 요약 | Qwen 4B 평가 후보. 기존 사람 검토 로그 요약만 수동 운영 범위에 포함 |
| 화면 UX·컴포넌트 상태 설계 | Sonnet 5.5 high |
| 시스템과 UI 계약 | Astra 6.2 high |
| 스크린샷 설명 | MiMo 9B·Gemma 12B 평가 후보. Gemma의 정확한 설치 태그와 시각 입력 지원은 확인 대상 |
| CSS·단순 UI 구현 | Sol 6.2 medium. 시각 변경이면 Browser QA는 기존 절차 적용 |
| 단일 함수 수정 초안 | MiMo 9B 평가 후보. 구현 배정은 위험에 맞는 Sol 경로 |
| 단순 버그·단일 함수 변경 | Sol 6.2 medium |
| CRUD·API, Helm·Kubernetes 설정 | 한정된 계약·단일 값·결정론적 확인은 Sol medium. 여러 경로, 호환성 조건 또는 설정 연계는 Sol high |
| 일반 frontend/backend | Sol 6.2 high |
| 복잡한 기능 | 확정된 설계 안의 복잡한 구현은 Sol 6.2 xhigh. 구조·권한·운영 위험이 있으면 Astra 행을 우선 |
| 구조 리팩터링, 인증·결제·권한, Kubernetes 운영 구조 | Astra 6.2 xhigh |

### 테스트 코드

| 종류 | 1순위 | 조건부 대안 |
| --- | --- | --- |
| 단일 함수 unit test, 기본 CRUD 테스트 | Sol 6.2 medium | 기존 승인된 Sol high |
| 테스트 케이스 초안 | Haiku 5.5 medium | Sol 6.2 medium |
| Mock·fixture 작성 | Luna 6 medium | Sol 6.2 medium |
| Component Test | Sol 6.2 medium | Sonnet 5.5 high |
| Integration Test | Sol 6.2 high | Sonnet 5.5 high |
| 보안·동시성 테스트 | Astra 6.2 high, 중요 불변식은 xhigh | Opus 5.5 high 후보. 권한과 역할 품질 확인 필요 |
| E2E 테스트 코드 | Sonnet 5.5 high | Sol 6.2 high |

MiMo는 테스트 코드 추천표에서 제외한다. 테스트 코드를 작성하는 Task와 기존 Playwright Browser QA Task는 각각 다른 역할·증거로 유지한다. 대안은 추천 결과에만 표시하며 provider 교체와 재시도를 실행하는 권한으로 해석하지 않는다.

### 통합, 독립 리뷰, 문서화

통합은 프로젝트가 이미 사용하는 Typecheck, Lint, Build, Test를 CLI 또는 CI에서 수행한다. Kubernetes 변경은 프로젝트의 Helm render와 schema 검사 결과를 수집한다. Coordinator가 사용자 수락 조건과 프로젝트 검증 계약에 따라 필수·선택 검사를 먼저 확정한다. 기존 필수 검사에 실행 근거나 같은 후보의 결과가 없거나 실패하면 기술 수락은 pending으로 유지한다. 새 추천의 평가 데이터나 선택형 진단이 없으면 Shadow 기록에 남긴다. 이 변경에서는 배포 실행을 추가하지 않는다.

| 마지막 후보에 반영된 실제 구현 모델 | 독립 리뷰 Shadow 추천 |
| --- | --- |
| Sol 6.2 | Fresh Astra 6.2 high, 중요 불변식이나 고위험 변경은 xhigh |
| Astra 6.2 | Fresh Opus 5.5 high, 중요 불변식이나 고위험 변경은 xhigh |
| Sonnet 5.5 | Fresh Astra 6.2 high. 고위험 변경의 기존 xhigh 검증 수준을 유지 |
| 여러 모델·확인 불가 | 신뢰 가능한 증거에 Astra 구현이 포함되면 상기 Opus 행을 제안한다. 그 외 혼합이거나 구현 계보를 확인할 수 없으면 fresh Astra xhigh |

Reviewer 분류에는 Coordinator가 수락한 통합 delta의 Task·Dispatch·변경 범위와 기존 provider metadata의 실제 model/effort 및 세션 식별자를 사용한다. 최종 후보에 일부라도 남은 기여를 집계한다. 최종 후보에 남은 경로와 수락된 delta를 대조해 전부 교체된 기여는 제외한다. 남은 기여를 안전하게 배정할 수 없거나 여러 receipt가 모순되면 구현 모델을 unknown으로 기록하고 fresh Astra xhigh를 추천한다. 후보의 fingerprint 자체가 일치하지 않으면 기존 동결·검증 절차를 다시 수행한다. Reviewer는 새 별도 세션에서 읽기 전용으로 동일 frozen candidate를 검토한다. 회사 자료가 새 provider에 넘어가려면 목적지 승인이 필요하다. 이 설계의 실제 필수 리뷰는 기존 Astra xhigh로 유지하며 Browser QA 배정과 복구도 그대로 적용한다.

| 문서 작업 | Shadow 추천 또는 처분 |
| --- | --- |
| CHANGELOG·커밋 메시지 초안 | Qwen 4B 평가 후보. 실제 작성에는 승인된 native 경로를 유지하고 커밋 메시지는 확인 가능한 diff에 근거 |
| README·일반 한국어 | Haiku 5.5 medium. 한국어는 기존 `write-me` 적용 |
| API 명세 | Terra 6.1 medium, 접근 또는 검증 근거 부족 시 Sol 6.2 medium |
| 복잡한 아키텍처 문서 | Sol 6.2 medium |
| 최종 검증 | Astra 6.2 xhigh Coordinator |

수동 Qwen 운영 범위는 개인 Run의 승인된 비민감 4K 로그 요약이다. 실패 로그를 사용할 때도 사람이 원문과 대조한다. 스크린샷 설명, 파일 요약, 코드·CHANGELOG·커밋 메시지 초안을 위한 로컬 추론 경로는 구현 범위에 포함하지 않는다. [수동 로컬 절차](https://github.com/soom-kang/coding-flow/blob/b41321b5a282d3fbd9a2d4690f29fc29b1a91a34/skills/coding-flow/references/local-runtime.md)

## 구현 및 호환성 경계

1. 추천 매트릭스는 모델 레지스트리에 한 번 정의하고 CLI와 문서가 같은 의미를 사용한다. Coordinator가 Task에 기존 역할, 위험 수준과 새 작업 유형을 기록한다. 구형 패킷의 누락된 유형은 기존 추천으로 처리한다. 추천 분기의 unknown과 unsupported 상태는 원인을 표시하고 기존 허용 실행의 동작을 바꾸지 않는다. 정책과 권한 위반은 기존 방식으로 보류한다.
2. 실제 배정, 최초 시작, 독립 세션 확인, 후보 fingerprint, Browser QA, 종료 확인, 동일 Task 자동 재시도 1회는 기존 Orca 계약으로 유지한다. Design 거절과 Browser QA 거절은 각기 scope가 달라 기존 helper를 유지한다. 수정 전 Policy 5 스킬 사본과 정책·레지스트리 핀을 보존한다. 라이브 Run은 기존 digest에 맞는 사본에서 재개하고, 일치하는 설치본을 찾을 수 없으면 checkpoint한다. [복구 계약](https://github.com/soom-kang/coding-flow/blob/b41321b5a282d3fbd9a2d4690f29fc29b1a91a34/skills/coding-flow/references/review-recovery.md)
3. 설계, 프런트엔드 구현, 테스트 코드와 독립 리뷰는 native Orca Task로 진행한다. 자료는 승인된 목적지에만 전달한다. 제공자를 바꿀 때는 해당 작업과 데이터 범위의 명시적 승인을 확인한다. 수동 로컬 요약은 승인된 비민감 개인 로그에 한한다.
4. 통합 검증은 프로젝트의 기존 명령과 CI 증거를 사용한다. 승인된 경로만 대상으로 baseline과 실행 대상 workspace를 고정한다. Fingerprint에는 정렬한 경로별 staged·unstaged 상태, rename 양쪽 경로, 삭제 표시와 실제 경로의 파일 bytes hash, 관련 untracked 항목을 포함한다. 같은 경로에 staged와 unstaged 변경이 있으면 둘 다 기록한다. 검증 실행 전후에 이 값이 달라지면 후보를 다시 고정하고 영향을 받는 검사를 다시 수행한다. Clean checkout의 CI 결과는 검증한 commit과 일치해야 한다. 미커밋 후보에는 CI가 검증 당시 같은 fingerprint를 제출한 경우만 CI 증거를 채택한다. 후보 바깥의 Run evidence에는 목록·hash·검사 상태를 저장한다. 민감 원문이나 credential은 복제하지 않는다. 기존 동결 계약을 지키는 작은 도구나 기존 도구 연결을 사용한다.
5. 승인 뒤 SKILL 진입점, 추천·검증 문서와 기존 아키텍처 그림을 갱신한다. 그림에서 실제 배정, Shadow 추천, 평가 후보 및 수동 Qwen 범위가 함께 식별되어야 한다.

## 수락 기준

- CLI fixture로 추천표의 대표 작업과 경계 조건을 실행한다. 단순 버그 Sol medium, CRUD의 두 effort, 일반 frontend Sol high, 권한 변경 Astra xhigh, unit test Sol medium, Mock/fixture Luna, E2E 코드 Sonnet, 일반 한국어 Haiku, API 명세 Terra 및 Sol 대안을 검증한다.
- 실제 구현 receipt의 모델에 따라 독립 리뷰 추천이 달라지는지 확인한다. 누락·혼합·불일치 receipt, fresh 세션 조건, 승인되지 않은 cross-provider 전달, R4 또는 미분류 입력, quota 관측의 불확실성과 기존 Browser QA fallback 위임을 테스트한다.
- Git과 CI fixture로 삭제·rename·untracked 파일, stale 후보, 거부된 권한, 검증 실패·누락이 각각 적절한 수락 상태를 내는지 확인한다. 승인되지 않은 실행, 실제 dispatch 모델 하향, 기존 retry 예산 변경이 없어야 한다.
- 이전·현재 Run 핀, 두 배정 모드와 자동 로컬 차단을 전체 회귀 테스트로 확인한다. 새 Run의 실제 검증에서는 worktree 격리, provider가 관측한 모델·effort, 추천과 실제 배정, 동일 후보의 기술 수락을 기록한다.

Policy 5 추천표 구현 후 오프라인 테스트 81개가 통과했다. Orca Run `run_9f816f7e68f3`에서 R2 CRUD는 Sol 6.2 medium을 추천하고 Sol 6.2 xhigh로 실행했다. 구현 출처를 연결한 독립 리뷰는 fresh Astra 6.2 high를 추천하고 fresh Astra 6.2 xhigh로 실행했다. [오프라인 검증](https://github.com/soom-kang/coding-flow/blob/b587dc4b33b524bcb7a0413da4e23a44aaf73888/docs/validation.md#role-specific-shadow-recommendations) · [Native Run 결과](https://github.com/soom-kang/coding-flow/blob/b587dc4b33b524bcb7a0413da4e23a44aaf73888/docs/validation.md#native-run-with-the-role-specific-shadow-matrix)

별도 승인 뒤 `2.2.0-dev.3`에서 신규 Run의 기본 모드를 `balanced`로 적용했다. UI/UX, 구현, 테스트 코드, 문서의 최초 배정에 권한이 확인된 추천을 적용할 수 있다. 필수 리뷰, Browser QA, 기존 복구 절차와 자동 Ollama 차단에는 같은 기준을 적용한다. 로컬 설치본의 오프라인 비교가 완료됐으며 실제 balanced Dispatch와 사용량은 사용자 시험 범위다. [Balanced 검증 기록](https://github.com/soom-kang/coding-flow/blob/b587dc4b33b524bcb7a0413da4e23a44aaf73888/docs/validation.md#balanced-first-assignments)

`v3.0.0`은 단일 스킬로 배포된다. 지원이 종료된 변형의 Run 입력은 checkpoint한다. [단일 스킬 배포 검증](https://github.com/soom-kang/coding-flow/blob/b587dc4b33b524bcb7a0413da4e23a44aaf73888/docs/validation.md#single-skill-package)
