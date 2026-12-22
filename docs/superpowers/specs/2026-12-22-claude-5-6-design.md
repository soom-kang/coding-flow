# Coding Flow v5.0.1 설계 · Claude 5.6과 통합 아키텍처

[실행 규칙](../../../skills/coding-flow/SKILL.md) · [구현 계획](../plans/2026-12-22-claude-5-6.md) · [기존 설계](2026-12-21-adaptive-planning-design-r2.md)

## 적용 범위

새 Run에서 Claude 모델을 교체한다. 역할, 배정 조건, effort, 정책 ID `adaptive-planning-v1`은 그대로 유지한다. 진행 중인 Run은 시작할 때 지정한 패키지로 이어간다.

| 역할 | 모델 ID | effort |
| --- | --- | --- |
| Planner Partner | `claude-opus-5-6` | 기본 medium, 복잡한 작업·구조 변경·Critical은 high |
| Architect | `claude-opus-5-6` | 기술 결정이 구현을 막을 때만 high |
| Critical Reviewer | `claude-sonnet-5-6`와 `claude-opus-5-6` | 각각 high, 둘 다 PASS |
| 그 외 UI 검토와 일반 비 UI 검토의 대체 모델 | `claude-sonnet-5-6` | high |
| 별도 QA | `claude-sonnet-5-6` | 모든 UI와 기존 검사로 확인하지 못한 핵심 흐름에 high |

## 표현 방식

**선택한 A안**은 기획부터 승인까지 각 단계의 모델과 effort를 한 장에 담는다. Coder 배정 순서와 검토 조건을 함께 볼 수 있다. 작은 화면에서는 README의 표로도 같은 정보를 확인할 수 있다.

B안은 기존처럼 전체 구조와 Coder 선택 순서를 두 그림으로 나눈다. 개별 조건을 크게 표시할 수 있지만 같은 작업의 기획·구현·검토 모델을 비교하려면 두 그림을 오가야 한다. 기존 Coder 선택 그림은 상세 자료로만 연결한다.

두 언어의 README와 독립 실행형 HTML에 같은 규칙을 적용한다. 이전 버전의 결정과 검토 결과는 당시 기록으로 보존한다. 설치, 배포, 기존 Run 이전은 이번 변경 범위에서 제외한다.
