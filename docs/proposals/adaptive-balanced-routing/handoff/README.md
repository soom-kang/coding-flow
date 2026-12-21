# Coding Flow Policy 8 · AGY 구현 안내

> 이전 버전 기록입니다. [현재 사용법](../../../../README.ko.md) · [자료 목록](../../../archive.md)

2026-12-17 · 기준 커밋 77c2ff6 (v4.1.0)

## 추천 모델

**Gemini 4 Neon high** (`gemini-4-neon-high`)로 전체 구현을 진행한다.

- `flow.py`의 상태 전이, 복구, 승계를 함께 바꾸는 작업이라 터미널 작업과 여러 파일 수정 능력이 중요하다. 공개 평가에서 Neon high는 Terminal-Bench 4.1 63.6%, Hydrogen high는 56.1%였다.
- Neon xhigh는 65.2%로 1.6%포인트 높지만 작업당 비용이 약 72%, 시간이 약 72% 더 든다. 설계를 오해하거나 같은 원인으로 두 번 실패한 단계에만 쓴다.
- Hydrogen은 이 구현의 주 작성자로 권하지 않는다. Orchestrator는 내부에서 모델을 나눠 쓰므로 작성 모델을 특정하기 어렵다.

출처: [Artificial Analysis의 Neon과 Hydrogen 비교](https://artificialanalysis.ai/models/comparisons/gemini-4-neon-vs-gemini-4-hydrogen), 2026-12-17 조회. AGY에서 이 저장소로 직접 측정한 값은 아니다.

## 실행 순서

1. AGY 계정이 회사에서 지급한 것이고 이 저장소를 보내도 되는지 확인한다.
2. 이 ZIP은 설계 문서를 포함한 참고 묶음이며 소스 코드는 들어 있지 않다. 원래 저장소에는 같은 문서가 이미 있다. 다른 복제본에서 작업하면 ZIP의 `docs/`를 저장소 루트에 복사한다.
3. 저장소 루트에서 `agy --model gemini-4-neon-high`를 실행한다.
4. `PROMPT.md` 전체를 붙여 넣는다. 권한 요청은 내용을 보고 승인하며 `--dangerously-skip-permissions`는 쓰지 않는다.
5. 구현이 끝나면 새 Claude 또는 Codex 세션에 `REVIEW-PROMPT.md`를 붙여 넣는다. 작성 모델이 자기 구현을 검토하지 않게 하기 위해서다.
6. 지적 사항은 원래 AGY 대화에 전달해 고친 뒤 다시 검토한다. 검토가 끝난 뒤 커밋 여부를 정한다.

중단된 작업은 `agy --continue`로 이어간다.

## 구현 뒤 남는 확인

실제 Orca에서 AGY 모델을 확인한 뒤에만 자료를 전달할 수 있는지는 자동 테스트로 확인할 수 없다. 첫 실제 Run 전에 확인하며, 안 되면 AGY 전송 승인을 기록하지 않고 Codex와 Claude로 실행한다.

## 구성

| 파일 | 용도 |
|---|---|
| `PROMPT.md` | AGY 구현 프롬프트 |
| `REVIEW-PROMPT.md` | Claude 또는 Codex용 검토 프롬프트 |
| `FIX-PROMPT.md` | 2026-12-18 독립 검토 결함 6건 수정 프롬프트 |
| `FIX-PROMPT-2.md` | 2026-12-18 재검토에서 남은 3건 수정 프롬프트 |
| `FIX-PROMPT-3.md` | 2026-12-18 3차 재검토에서 남은 5건 수정 프롬프트 |
| `FIX-PROMPT-4.md` | 2026-12-18 4차 재검토의 Run 색인 결함 수정 프롬프트 |
| `FIX-PROMPT-5.md` | 2026-12-18 마지막 수정 프롬프트(MAJOR 1건, Ctrl-C 되돌리기, 운용 문서) |
| `repro/` | 결함 재현 스크립트(1차 `repro*.py`, 2차 `recheck*.py`, 3차 `probe3.py`, 4차 `probe4.py`·`probe5.py`, 5차 `probe6.py`·`probe6r.py`) |
| `docs/superpowers/specs/2026-12-17-adaptive-balanced-routing-design.md` | 구현 기준 |
| `docs/proposals/adaptive-balanced-routing/OPTIMIZATION.md` | 모델 선택 근거 |
| `docs/proposals/adaptive-balanced-routing/architecture.html` | 작동 구조 |
