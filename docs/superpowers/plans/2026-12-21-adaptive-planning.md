# Coding Flow 5.0.0 구현 기록

[사용 안내](../../../README.ko.md) · [설계안 r2](../specs/2026-12-21-adaptive-planning-design-r2.md) · [실행 규칙](../../../skills/coding-flow/SKILL.md)

2026-12-21에 기존 Python 실행기와 테스트·재현 스크립트를 제거하고 Orca의 작업 배정 기능을 사용하는 스킬로 바꿨습니다. 배포 폴더에는 `SKILL.md`, `agents/openai.yaml`, `LICENSE`만 포함합니다.

## 설계에서 구현으로

- Lead는 원래 대화에 작업 상태와 수용 여부를 남깁니다. 설계안의 `flow accept`는 대화에 기록하는 판정 이름입니다.
- 신규 검증 코드는 기본 0개입니다. 예외가 필요하면 QA가 Lead에게 요청하고, 허용된 작업만 Coder가 맡습니다.
- 모델 배정은 [구현 모델 선택 그림](../../assets/routing-ko.svg)의 우선순위를 따릅니다. 작은 UI 수정도 독립 리뷰와 QA를 거칩니다.

## 검토 범위

Claude Opus 5.5 xhigh가 설계안, Orca 가이드와 구현을 독립적으로 검토한 결과는 `defects_found`였습니다. 이후 UI 단독 기획 조건, 구조 변경 시 Partner의 effort, 기술 결정 권한, QA의 코드 작성 제한, 기존 설치본 교체 절차를 수정했습니다.

수정본은 추가 독립 검토를 받지 않았습니다. 실제 Orca Run에서 모델 배정, 중단 후 복구, 토큰 절감 효과는 확인하지 않았습니다.
