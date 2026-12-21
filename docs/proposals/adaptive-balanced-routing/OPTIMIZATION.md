# Coding Flow 모델 구성 최적화 제안

> 이전 버전 기록입니다. [현재 사용법](../../../README.ko.md) · [자료 목록](../../archive.md)

2026-12-17 KST 제안 · 2026-12-18 v4.2.0 구현 · [설계 문서](../../superpowers/specs/2026-12-17-adaptive-balanced-routing-design.md)에 반영한 모델 선택의 근거

## 결론

AGY를 Sol 장애 때만 쓰는 대체 작성자가 아니라 **평소의 독립 검토자**로 쓴다. 구현은 Codex가 맡고, Claude는 UI QA와 Critical 검토에 집중한다. AGY 작성은 절약 구성의 S에서 Hydrogen high로만 쓴다. 사용자 결정에 따라 별도 비교 실험 없이 구현하며, AGY는 Run마다 전송을 승인한 경우에만 쓴다.

## 근거 수치

Artificial Analysis Coding Agent Index v2.1, 2026-12-17 조회. 비용은 API 환산 평균, 토큰에는 캐시 입력이 포함된다.

| 모델 · effort | 지수 | 코드 이해(QnA) | 비용/작업 | 시간 | 토큰 |
|---|---:|---:|---:|---:|---:|
| Sol 6.2 medium | 45 | 50 | $0.57 | 8.4분 | 2.28M |
| Sol 6.2 high | 47 | 51 | $0.76 | 10.6분 | 2.96M |
| Sol 6.2 xhigh | 50 | 51 | $0.90 | 12.6분 | 3.26M |
| Astra 6.3 medium | 50 | 47 | $1.05 | 8.1분 | 0.90M |
| Astra 6.3 high | 54 | 50 | $2.15 | 10.5분 | 2.10M |
| Astra 6.3 xhigh | 54 | 52 | $3.35 | 14.4분 | 3.49M |
| Sonnet 5.5 medium | 29 | 42 | $0.63 | 11.1분 | 1.75M |
| Opus 5.5 medium | 47 | 60 | $1.88 | 17.4분 | 2.80M |
| Neon xhigh (AGY) | 59 | 68 | $6.86 | 30.5분 | 13.8M |
| Carbon high (AGY) | 55 | 64 | $9.75 | 33.6분 | 15.4M |
| Hydrogen xhigh (AGY) | 52 | 60 | $4.45 | 32.1분 | 18.5M |

AGY의 낮은 effort는 위 지수에 없다. 아래는 같은 기관의 별도 모델 평가이며 비용과 시간은 위 표와 비교할 수 없다.

| 모델 · effort | FrontierCode | Terminal-Bench 4.1 | 비용/작업 | 시간 |
|---|---:|---:|---:|---:|
| Neon xhigh | 44.4% | 65.2% | $6.44 | 19.8분 |
| Neon high | 43.3% | 63.6% | $3.74 | 11.5분 |
| Neon medium | 36.9% | 55.1% | $1.90 | 6.3분 |
| Hydrogen high | 36.3% | 56.1% | $1.87 | 7.4분 |
| Hydrogen medium | 31.5% | 28.3% | $0.80 | 3.5분 |

출처: [AGY와 Codex 비교](https://artificialanalysis.ai/agents/coding-agents/comparisons/antigravity-cli-vs-codex), [Claude Code와 Codex 비교](https://artificialanalysis.ai/agents/coding-agents/comparisons/claude-code-vs-codex), [Neon과 Hydrogen 비교](https://artificialanalysis.ai/models/comparisons/gemini-4-neon-vs-gemini-4-hydrogen).

코드 리뷰는 [Kodus 평가](https://kodus.io/en/best-llms-for-code-review/)에서 결함 재현율이 Astra 6.3 58.8%, Opus 5.5 29.8%, Sonnet 5.5 26.9%였다. 리뷰 제품 회사의 자체 평가이고 effort가 명시되지 않았다. **Neon의 리뷰 성능 자료는 찾지 못했다.** Neon을 검토 후보로 고른 근거는 코드 이해 점수와 별도 한도이며, 리뷰 품질은 측정하지 않은 채 적용한다.

## 이전 설계에서 고친 점

1. **Hydrogen medium은 작성자로 약하다.** high에서 medium으로 내리면 Terminal-Bench가 56.1%에서 28.3%로 떨어진다. 작성에는 high를 쓴다.
2. **Sonnet medium은 구현과 AGY 작성분 검토에 쓰지 않는다.** 구현 지수가 29로 Sol medium의 45보다 크게 낮다. 검토는 high를 유지한다.
3. **Astra xhigh의 추가 효과가 보이지 않는다.** high와 지수가 같고 비용은 56%, 시간은 37% 많다. 실험을 하지 않으므로 Critical은 안전하게 xhigh를 유지한다.
4. **필수 검토가 Claude 한도 하나에 몰려 있다.** AGY는 Gemini와 Claude·GPT의 한도를 따로 표시한다. Neon 검토를 평소에 쓰면 Claude 사용을 줄일 수 있다.
5. **AGY를 장애 때만 쓰면 효과가 작다.** Codex 공유 한도가 끝나면 조율자도 멈춘다. 소진되기 전부터 일을 나눠야 한다.
6. **토큰과 한도는 다른 목표다.** Astra medium은 Sol high보다 토큰이 70%, 시간이 24% 적지만 비용은 38% 많다. Codex 크레딧 단가도 Astra가 Sol의 4배다.

## 제안 구성

| 등급 | 작성 | 필수 검토 | 한도 절약 구성 |
|---|---|---|---|
| S | Sol medium | 기존 검사 | 작성을 Hydrogen high로 옮기고 Sonnet high 검토 추가 |
| M | Astra medium | Neon high | Sol high 작성 |
| M, UI 변경 | Astra medium | Sonnet high와 Playwright QA | Sol high 작성 |
| L | Astra high | Neon high, UI는 Sonnet high | Sol xhigh 작성 |
| Critical | Astra xhigh | Sonnet high와 Opus high | 없음, 부족하면 HOLD |

- 조율자는 Astra high를 유지한다. 설계가 막힌 L과 Critical에서만 Opus high를 호출한다.
- 원인을 모르는 큰 저장소에서는 Hydrogen high가 읽기 전용으로 관련 파일과 호출 관계를 먼저 찾는다. 작은 작업에는 세션만 늘어나므로 쓰지 않는다.
- Neon 검토가 불가하면 Sonnet high를 쓴다. 둘 다 불가하면 작성 전에 Sol 작성과 별도 Astra high 검토로 바꾼다. Astra가 이미 썼다면 같은 모델이 검토할 수 없으므로 HOLD한다.
- AGY가 작성하면 검토는 Claude 또는 Codex가 맡는다.
- Carbon, Argon, Orchestrator, Luna, Haiku, AGY 경유 Claude는 기본 배정에서 뺀다. Orchestrator는 내부에서 모델을 나눠 쓰므로 실제 작성 모델을 특정하기 어렵다. Fable은 기존 규칙대로 제외한다.
- Fast는 사용량이 2배, Sol Ultrafast는 6배이므로 사용자가 요청할 때만 쓴다.

## 시나리오

| 상황 | 작성 → 검토 | 기대 효과 또는 처리 |
|---|---|---|
| 작은 버그 수정, 기존 검사 충분 | Sol medium → 검사 | 세션 최소, 추가 검토 없음 |
| 일반 기능 추가 | Astra medium → Neon high | 작성 토큰·시간 절감, Claude 한도 보존 |
| 화면 동작 변경 | Astra medium → Sonnet high + QA | Neon은 QA를 맡지 않음 |
| 원인을 모르는 여러 파일의 버그 | Hydrogen high 탐색 → Astra high → Neon high | 탐색 비용을 AGY로 옮김 |
| 복잡한 계약 변경 | Astra high → Neon high | Sol high보다 지수 7점 높음, 비용은 2.8배 |
| 권한·결제 변경 | Astra xhigh → Sonnet high + Opus high | 속도보다 보호 우선 |
| Codex 한도를 아끼고 싶음 | 새 Run에서 절약 구성 선택: S는 Hydrogen high, M은 Sol high, L은 Sol xhigh | 조율자용 한도 확보, 진행 중인 Run은 바꾸지 않음 |
| Claude 한도 소진 | 일반 M/L은 Neon high 검토, UI는 Sol 작성 → 별도 Astra high + QA | Astra가 이미 쓴 UI 변경과 Critical은 HOLD |
| AGY 한도 소진 | 검토를 Sonnet high로 전환 | 기존 Policy 7과 같은 검토 구성 |
| Codex 공유 한도 소진 | 신규 배정 없음 | 조율자가 복구될 때까지 HOLD |

## 토큰과 시간을 줄이는 구조

- 검사를 먼저 실행하고 실패하면 검토를 시작하지 않는다.
- 일반 M/L 재검토는 같은 검토 세션에 변경분과 이전 지적만 보낸다. 범위나 계약이 바뀌거나 Critical이면 전체를 다시 검토한다.
- Context pack을 한 번 만들고 역할별로 필요한 파일만 전달한다.
- AGY 사용량은 세션 시작과 종료 시점에만 확인한다.

## 첫 사용 전 조건

1. **사용 허가:** AGY 계정이 회사에서 지급한 것인지, 회사 코드를 보낼 수 있는지 확인한다.
2. **실행 확인:** Orca에서 AGY의 실제 모델과 effort를 확인한 뒤에 자료를 전달할 수 있는지 검증한다. 모델 목록과 effort 지정은 2026-12-17 Orca 1.4.312에서 확인했다.

실제 Run에서 총토큰, 총시간, 공급사별 한도 사용량, 재작업, 놓친 결함을 기록한다. 공개 벤치마크의 작성 수치는 전체 흐름의 절감률이 아니다.
