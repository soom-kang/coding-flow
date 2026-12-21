# Coding Flow Policy 5 설계안

> 이전 버전 기록입니다. [현재 사용법](../../../README.ko.md) · [자료 목록](../../archive.md)

2026-12-07 KST · Policy 5 설계 및 운영 현황 · 기준 checkout `851249e` (v2.1.0, Policy 4)

## 목적과 기준선

새 Run에서 승인된 Claude Code·Codex 구독의 사용량과 작업 난이도를 고려해 모델과 effort를 추천한다. M4 Max에서 다른 작업의 응답성을 보존하고, 추론 결과를 수락하는 책임은 기존 native worker와 coordinator에게 둔다. 다운로드한 두 RFC의 모델 순위, 메모리 추정과 절감률은 검증할 가설이다.

- Policy 4의 YAML과 Task routing은 일반 구현에 Sol xhigh를 지정한다. Scheduling에는 같은 역할에 medium/high/xhigh 기준이 있다. Shadow에서 비교할 기준은 역할별 YAML과 Task routing의 xhigh이며, 기존 Run에 이미 내린 결정과 원래의 scheduling 문서는 그대로 보존한다. [역할 선언](https://github.com/soom-kang/coding-flow/blob/b41321b5a282d3fbd9a2d4690f29fc29b1a91a34/skills/coding-flow/references/v4/workflow.yaml) · [역할별 절차](https://github.com/soom-kang/coding-flow/blob/b41321b5a282d3fbd9a2d4690f29fc29b1a91a34/skills/coding-flow/references/v4/references/task-routing.md) · [스케줄링](https://github.com/soom-kang/coding-flow/blob/b41321b5a282d3fbd9a2d4690f29fc29b1a91a34/skills/coding-flow/references/v4/references/scheduling.md)
- `opus_route.py`는 구버전의 independent review 입력도 받는다. Policy 5에서는 design에만 이 helper를 호출한다. Browser QA는 Task·Dispatch까지 묶는 별도 계약이 있어 기존 helper가 계속 소유한다. 두 helper의 CLI와 구버전 호출 경로를 보존한다. [Opus helper](https://github.com/soom-kang/coding-flow/blob/769bbb441654642993ffd1ec5d65b5cc49689d20/skills/coding-flow/scripts/opus_route.py) · [Browser QA helper](https://github.com/soom-kang/coding-flow/blob/851249eea389681c6363eaecda429687502da3c0/skills/coding-flow/scripts/browser_qa.py)
- 이 checkout에서 기존 unittest 33개가 통과했다. 저장소에는 12월 6일 Orca 1.4.291에서 수행한 native Browser QA, 통제된 denial로 유도한 동일 Task 복구, Policy 3 재개 결과가 있다. 이 기준선을 잡을 당시 새 라우터의 native 실행은 검증 전이었다. 이후 실제 Orca shadow Run의 배정과 추천을 검증했다. [기존 검증 기록](https://github.com/soom-kang/coding-flow/blob/b587dc4b33b524bcb7a0413da4e23a44aaf73888/docs/validation.md)
- 로컬 확인 결과는 Orca 1.4.293, Codex CLI 0.174.0, Claude Code 2.1.337, macOS 26.7.3, Apple M4 Max 및 물리 메모리 38,654,705,664 bytes다. Ollama 0.40.21의 loopback API가 응답했다. 확인 시점에 로드된 모델은 0개였고 제안서의 두 q4_K_M 태그가 등록돼 있지 않았다. 이후 사용자가 알려준 두 태그는 같은 API에서 전체 digest와 설치 크기를 확인했다. 설치된 Codex가 생성한 protocol schema에 `rateLimitsByLimitId`, `usedPercent`, `resetsAt`이 있다. 이 시점에는 구독 잔여량, 현재 계정의 모델 접근권한, 로컬 추론 성능을 측정하지 않았다. 후속 로컬 실측은 검증 기록에 남겼다.

## 구현 결과

초기 배포는 새 Run의 기본값을 `shadow`로 뒀다. `2.2.0-dev.3`부터는 `balanced`가 기본이며 신규 Run에서 `shadow`를 명시적으로 선택할 수 있다. 라우터는 읽기 전용 JSON 결정을 출력하고, 실제 실행은 Coordinator가 Orca native 절차로 처리한다. 기본 역할, 스케줄, 속도와 복구 기준은 Policy 4를 사용한다. [라우터 계약과 재현 예제](https://github.com/soom-kang/coding-flow/blob/b41321b5a282d3fbd9a2d4690f29fc29b1a91a34/skills/coding-flow/references/adaptive-router.md)

Quota 수집은 coordinator가 독립적으로 바인딩한 관측을 주입하는 경계에서 끝난다. 로컬 sampler는 확인하지 못한 센서를 unknown으로 반환한다. 배포 패키지의 추론 경로는 오프라인 fixture다. 별도의 실제 Orca shadow Run에서 배정과 추천을, Chrome을 사용하는 M4 Max에서 로컬 품질과 자원 조건을 측정했다. 전용 instance 접근 제어, 실제 구독 한도 및 자동 로컬 실행은 미검증이다. [오프라인 검증 결과](https://github.com/soom-kang/coding-flow/blob/b587dc4b33b524bcb7a0413da4e23a44aaf73888/docs/validation.md#policy-5-shadow)

## Approaches

| 접근 | 얻는 것 | 비용 또는 제약 |
| --- | --- | --- |
| **기존 스킬에 순수 함수와 shadow 경로 추가 (권장)** | 실제 native 선택과 동일 입력의 추천을 비교할 수 있다. Coordinator, Task, 복구 소유자가 하나다. | rollout 초기에 실제 구독 사용량은 기존과 같다. |
| 현재 Policy 4를 제자리에서 수정 | 진입점 변경량이 작다. | 같은 버전의 Run을 재개해도 의미가 달라지고 이전 결정을 재현하기 어렵다. |
| 별도 상주 scheduler와 모델 서비스 도입 | 전역 사용량 집계와 예약을 한곳에서 할 수 있다. | Orca의 start·settlement와 두 번째 상태 저장소를 조정해야 한다. 공급자 예약 API와 로컬 worker 계약도 확인이 필요하다. |

## 진입점과 역할

새 Run은 Policy 5와 선택한 모드를 기록한다. Coordinator가 Policy 4 기준, 추천과 유효 배정을 구분해 기록한다. Shadow의 실제 실행은 기존 배정 기준을 사용한다. Balanced는 승인된 작업 분류, 권한과 계정 접근을 확인해 최초 배정의 후보를 적용한다. 기존 권한·owner·writer·복구 검사가 실패하면 실행은 보류한다. 두 모드 모두 자동 로컬 추론은 비활성이다.

Policy 4를 명시적으로 선택할 수 있다. `references/v4/`에는 Policy 4의 YAML과 진입점, 필요한 참조를 보존한다. 현재 배포는 단일 Coding Flow 스킬을 사용한다. 기존 Run은 기록된 스킬과 정책 핀을 확인하고, 지원되지 않는 경로는 checkpoint한다.

Run 생성 시 policy version, 규칙·registry digest, mode, owner, workspace를 고정한다. 재개 시 기록된 조합을 재현할 수 없으면 해당 Run을 checkpoint한다. 실행 결과와 사용량은 실제 provider 기록이 확인되는 범위에서 남긴다.

| 단계 | Shadow의 실행 기준 | Policy 5 추천 |
| --- | --- | --- |
| Coordinator, 설계, UI/UX | 원래 Astra xhigh owner, Opus 설계, 필요 시 Astra UI/UX | 기존 역할·effort 및 승인된 설계 fallback 적용 |
| 일반 구현 | Sol 6.2 xhigh | Coordinator가 분류한 R1은 medium, R2는 high, 판단이 확정된 R3는 xhigh |
| 복잡한 구현·R4 | Astra 6.2 xhigh | 모호한 불변식, 보안·마이그레이션·운영 복구는 Astra. 위험이 미분류이면 적응형 선택 보류 |
| 테스트·문서 | Sol high 테스트, Sol medium 문서, 한국어는 write-me | 필수 writer를 유지. 선택형 R0/R1 비민감 로그 요약에 한해 Qwen을 검토하고 사람이 원문과 대조 |
| 독립 리뷰·Browser QA | fresh Astra xhigh, 브라우저 변경 시 별도 fresh Sonnet high | 동일 frozen candidate에서 검증. Browser QA의 scoped denial·승인이 있는 경우만 기존 Sol 6.1 high fallback |

## 결정과 실행의 경계

1. 설치된 Python 표준 라이브러리로 `adaptive_route.py --input <file>`을 제공한다. JSON의 schema version, 주입된 시각, policy/registry digest, Run·Task·host·opaque account binding, 역할·위험도, 목적지·구독·capability 승인, native history, 선택적 quota/resource 관측을 검증한다. 정책과 registry는 배포 파일을 신뢰 기준으로 삼는다. 작업 입력의 `validated=true`만으로 기능을 활성화할 수 없다. 규칙표는 한 곳에서 관리하고 YAML과 구현의 일치 여부를 검사한다.
2. 출력에 `decision_id`, `mode`, `effective_route`, `recommendation`, `reason_codes`, `valid_until`, `required_checks`를 둔다. 동일 입력은 같은 결과를 낸다. Shadow의 effective route는 기존 절차를 가리킨다. 추천은 native 모델/effort, draft, hold 또는 N/A다. 손상된 입력은 분류 가능한 오류로 반환한다. 어떠한 출력도 start 권한을 부여하지 않는다.
3. Coordinator가 Dispatch 직전에 승인, 원본 native history, 최신 자원·한도와 입력 유효기간을 재확인한다. Native worker 최대 4개, Task당 writer 1개, 서로 다른 write scope와 격리된 worktree, 검증한 선행 결과를 요구한다. 이미 시도한 Task는 기존 복구로 보낸다. 유실된 start·살아 있는 writer·종료 불명은 reconcile한다. `ready`와 `failed/blocked`의 서로 다른 교체 경로가 기존 retry 1회를 공유한다. Router에는 예약·재시도·Run 변경 권한이 없다.
4. Speed 기본값은 Standard다. 기존 Fast 규칙에는 현재 사용자 요청과 실제 구독 포함 여부 및 native 설정 확인이 필요하다. 설치 버전의 `worker-start --help`에는 model/effort와 retry가 있고 speed flag는 나타나지 않았다. 과금 모드·데이터 목적지가 확인되지 않으면 그 경로는 보류한다.

## 구독 한도와 관측

Codex의 승인된 App Server 응답 또는 Claude Code의 승인된 statusline에서 필요한 window 필드만 정규화한다. 최초 버전은 주입받은 관측을 지원한다. 동일 계정·호스트 연결을 확인한 수집기만 추후 opt-in할 수 있다. 계정 변경, 전역 hook 설치, 키 인증, 추가 결제, credit 소비·구매 동작은 범위 밖이다. 출처는 설치된 protocol schema, provider 문서와 해당 세션의 scoped receipt 순으로 용도에 맞춰 확인한다. [Codex App Server](https://learn.chatgpt.com/docs/app-server) · [Claude Code statusline](https://code.claude.com/docs/en/statusline)

계정·bucket·window를 보존한다. 120초 이상 경과, reset 도달, 미래 시각, 적용 범위 불일치, 유효 window 없음은 `unknown`이다. 알려진 적용 window 중 가장 높은 사용률로 70/85/95% 경계를 평가한다. 70%부터 낮은 비용의 허용 후보를 우선하되 품질 하한을 지키고, 85%부터 선택형 Qwen 로그 요약의 로컬 자원 조건을 검토하며, 95% 이상에서는 해당 선택형 요약의 보류를 권한다. 이 기준은 실험 정책이다. 100%, 일반 429, context 사용량은 Opus/Browser QA의 denial로 변환하지 않는다. 실제 denial은 기존 역할별 scope와 reset/expiry 규칙을 적용한다. 자료가 없으면 원래 구독 경로에서 진행할 수 있는 범위를 유지한다.

Shadow에서 R1/R2 구현의 집행에는 기존 Sol xhigh 경로를 적용한다. 높은 사용률에서도 필수 테스트·최종 문서·독립 리뷰에는 기존 역할과 수락 조건을 적용한다. 선택형은 coordinator가 원래 acceptance에 필요 없다고 표시한 R0/R1의 `log_summary`다. 개인정보나 회사 자료가 없는 입력과 사람 검토 계획을 확인한다. 필수 산출물을 만드는 writer와 선택형 요약은 별도 필드로 표현한다.

선택형 요약에서 85% 미만 또는 `unknown`이면 기존 native 경로를 비교 결과에 표시한다. 85–95% 미만에서는 개인 Run, 승인된 비민감 입력과 사람 검토가 확인된 경우에 Qwen의 로컬 자원 조건을 평가한다. Shadow의 실행 경로는 기존 native 절차다. 95% 이상은 선택형 요약만 보류한다.

## M4 Max에서의 Ollama

운영자가 승인된 비민감 로그를 Qwen에 보내고 지정한 사람이 초안을 원문과 대조하는 수동 절차를 사용한다. 현재 Local Adapter는 이 제약을 검사하는 오프라인 fixture를 제공한다. 실제 자동 추론은 꺼져 있다. [수동 실행과 검토 절차](https://github.com/soom-kang/coding-flow/blob/b41321b5a282d3fbd9a2d4690f29fc29b1a91a34/skills/coding-flow/references/local-runtime.md)

- 레지스트리에는 `qwen3.5:4b-mlx`(로그 요약)만 둔다. Chrome을 사용한 확장 시험에서 Qwen은 4K로 6건을 완료했고 로그 사실 14/15를 보존했다. MiMo는 8K·4K·2K 로딩에서 압력 경고가 발생했다. 문서 초안의 기한 누락과 02시대 오역도 확인돼 로컬 문서 및 단위 테스트 초안을 플랜에서 제외했다. [확장 시험](https://github.com/soom-kang/coding-flow/blob/b587dc4b33b524bcb7a0413da4e23a44aaf73888/docs/validation.md#expanded-korean-sample-with-chrome-running) 승인된 전용 loopback instance, 실제 digest와 모델별 검증 기록을 요구한다. 공유 instance에서 빈 `/api/ps`를 읽은 것만으로 전용 사용권이 성립하지 않는다. [Ollama loaded models](https://docs.ollama.com/api/ps)
- 정상 memory pressure, 60초간 swap 증가 없음, nominal thermal, 최근 10초 GPU 측정, 검증된 가용 메모리 추정과 host 일치가 필요하다. Qwen의 비교 기준은 여유 14 GiB 이상과 GPU 30% 미만이다. 필수 관측이 10초 이상 지났거나 unknown, 사용자 busy, build·영상·Browser QA 부하이면 local을 제외한다. 수집기는 요청 시 읽기 전용으로 작동하며 사용할 수 없는 센서는 unknown이다.
- 단일 사용자 Mac의 모든 Run이 공유하는 OS lock 한 개로 요청을 직렬화한다. 승인된 전용 instance만 대상으로 lock 획득 후 자원과 모델을 재확인한다. 다른 macOS 사용자나 다른 프로세스까지 배타적 사용을 보장할 수 없는 instance는 제외한다. HTTP 전송 전 지속 가능한 in-flight 표식을 기록한다. 프로세스가 죽어 lock이 풀려도 표식이 남도록 한다. 연결 종료·timeout·응답 유실 시 다음 요청을 차단하고 관리자가 전용 instance의 종료 또는 해당 요청의 종료를 확인한 뒤에만 해제한다.
- 현재 설치에서 검증된 배타성 수단은 없다. 최초 배포는 실제 HTTP 추론을 기본 차단하고 테스트에서 격리된 전송 대역을 주입한다. 실제 기기 PoC를 열려면 운영자가 준비한 전용 endpoint의 접근 제어가 adapter만 허용하는지 확인한다. Adapter를 통한 요청 성공과 lock에 참여하지 않는 별도 client의 직접 접속 거절을 함께 관측해 host, endpoint, instance/process 시작 식별자, 접근 제어 revision에 묶어 기록한다. 재시작·설정 변경 시 재검증한다. 기본 공유 포트, 다른 포트 번호, 자기 선언 플래그만으로는 이 기록을 만들 수 없다. 설치 환경에서 이를 입증할 수 없으면 기기 PoC는 보류한다.
- 수동 절차와 fixture는 4K context, 동시 요청 1개, `keep_alive=0`, 45초 및 출력 512 토큰을 상한으로 둔다. 고정 loopback과 allowlist를 사용하고 proxy·redirect를 차단한다. digest, 입력 크기, 전체 deadline, 응답 바이트, 모델명, 완료 사유, schema를 검사한다. 오류와 잘린 출력은 폐기한다. 지정한 사람이 ID, 시각과 시간대, 수량, 결과, 미확인 사항을 원본과 대조한 뒤에만 초안을 사용한다. 실패가 native retry를 소비하거나 새 writer를 만들 수 없다. [Ollama Chat API](https://docs.ollama.com/api/chat)

## 단계별 수락과 롤백

| 단계 | 변경 및 검증 | 다음 단계의 조건 |
| --- | --- | --- |
| 1. 버전 격리 | 기본 Policy 4 재개, 이전 helper CLI, known role의 shadow 기준 회귀 | 이전 Run이 같은 owner·workspace·gate를 사용하고 이전 핀이 새 패키지에서 checkpoint하는지 확인 |
| 2. 순수 라우터와 quota | 동일 입력 재실행, 대표 R1/R4, 다중 bucket, 만료·잘못된 account, 100% 대 scoped denial, 유실된 start, retry 소진 | 기존 33개에 해당하는 동작과 신규 양성·음성 fixture 통과. Shadow를 정상 스킬 진입점에서 사용 가능 |
| 3. Resource Guard와 Adapter | synthetic endpoint로 경합, lease 후 pressure 변화, digest 변경, 응답 유실·프로세스 종료·재시작, 불완전 응답, 회사 자료·외부 목적지 차단 | 실제 모델 없이도 모든 차단 경로와 유일한 허용 경로를 재현. 출시 기본값 off |
| 4. 기기·구독 PoC | 별도 승인된 전용 instance와 비민감 입력으로 정상 foreground baseline과 비교. 태그·digest·context별 latency, foreground p95, swap/pressure, 오류와 native 검수 비용 기록 | 역할별 holdout 30건 중 정확 27건 이상, critical 오류 0, foreground p95 증가 10% 이내, 로컬 실행 10 GiB 목표 및 모델별 deadline 충족. 미측정은 off |
| 5. Native 검증과 문서 | bound Orca 세션에서 새 shadow Run, 분실 응답·복구, 같은 candidate의 독립 리뷰·필요 시 Browser QA | 실제 실행과 fixture 결과를 구분해 기록한다. Balanced 배정의 실사용 품질과 비용은 사용자가 확인한다. |

Balanced 실사용 비교에서는 동일한 필수 검증 기준과 실제 model/effort를 확인한다. 소요 시간에는 검수와 재작업 시간을 포함한다. Task에 귀속할 수 있는 토큰 사용량은 provider가 보고한 범위에서 수집한다. 계정 전체 window 증감만 있으면 Task별 절감은 미측정으로 기록한다.

Run evidence에는 결정 hash, reason, 관측 시각, opaque binding, 요청/실행/관측한 모델과 effort, native receipt 위치, 검증 결과를 남긴다. 프롬프트·transcript·credential·원문 로그는 기록 대상에서 제외한다. 문제가 생기면 신규 Run에서 Policy 4를 선택하고 이미 시작된 Run은 원래 버전에서 checkpoint·복구한다.

구현자는 패키지의 기존 Python·unittest 관례에 맞춰 내부 파일 경계와 fixture 이름을 정한다. 실제 구독 연결, 모델 설치, 전용 서버 시작, canary 활성화는 각각 별도 실행 조건이다. 설계 승인은 구현과 오프라인 검증 범위에 적용한다.
