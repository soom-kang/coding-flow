# 이전 버전 자료

[현재 사용법](../README.ko.md) · [전체 문서](../README.md#document-index) · [변경 이력](../CHANGELOG.md)

이 문서들은 당시 설계와 의사결정을 추적할 때 사용합니다. 이전 명령과 프롬프트에는 5.0.0에서 제거한 실행기, 검증 스크립트, 로컬 평가 자료가 등장합니다. 새 작업을 시작할 때는 [현재 실행 규칙](../skills/coding-flow/SKILL.md)을 따르세요.

## v5.0.0 · 선택적 병렬 기획

[설계안 r2와 리뷰 기록](superpowers/specs/2026-12-21-adaptive-planning-design-r2.md) · [초안](superpowers/specs/2026-12-21-adaptive-planning-design.md) · [구현 기록](superpowers/plans/2026-12-21-adaptive-planning.md)

이 기록의 모델명은 v5.0.0 기준입니다. [v5.0.1 설계안](superpowers/specs/2026-12-22-claude-5-6-design.md)에서 Claude 모델 변경 사항을, [통합 그림](assets/architecture-ko.svg)에서 단계별 모델과 effort를 확인할 수 있습니다.

## Policy 8 · Adaptive Balanced Routing

- [모델 구성 최적화 제안](proposals/adaptive-balanced-routing/OPTIMIZATION.md) · [구조도](proposals/adaptive-balanced-routing/architecture.html) · [설계안](superpowers/specs/2026-12-17-adaptive-balanced-routing-design.md)
- [AGY 인수인계](proposals/adaptive-balanced-routing/handoff/README.md) · [구현 요청](proposals/adaptive-balanced-routing/handoff/PROMPT.md) · [리뷰 요청](proposals/adaptive-balanced-routing/handoff/REVIEW-PROMPT.md)
- 수정 요청 [1차](proposals/adaptive-balanced-routing/handoff/FIX-PROMPT.md) · [2차](proposals/adaptive-balanced-routing/handoff/FIX-PROMPT-2.md) · [3차](proposals/adaptive-balanced-routing/handoff/FIX-PROMPT-3.md) · [4차](proposals/adaptive-balanced-routing/handoff/FIX-PROMPT-4.md) · [5차](proposals/adaptive-balanced-routing/handoff/FIX-PROMPT-5.md)

## Adaptive Lean Plus와 초기 경량화 제안

- [Adaptive Lean Plus 제안서](proposals/adaptive-lean-plus/PROPOSAL.md) · [단계별 요청](proposals/adaptive-lean-plus/PROMPTS.md) · [구현 요청](proposals/adaptive-lean-plus/IMPLEMENTATION_PROMPT.md)
- [비용과 실행 시간 분석](proposals/coding-flow-lean/README.md) · [구조 변경 전후](proposals/coding-flow-lean/architecture-delta.html) · [작업 등급별 배정](proposals/coding-flow-lean/tier-routing.html)

## 역할과 모델 배정의 초기 설계

- [역할별 모델 배정](superpowers/specs/2026-12-07-coding-flow-role-model-routing-design.md) · [구현 계획](superpowers/plans/2026-12-07-coding-flow-role-model-routing.md)
- [모델 선택 규칙](superpowers/specs/2026-12-07-adaptive-model-router-design.md) · [Policy 5 비교 계획](superpowers/plans/2026-12-07-policy-5-shadow.md)
