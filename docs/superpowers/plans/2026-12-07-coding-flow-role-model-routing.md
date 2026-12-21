# Coding Flow 역할별 Shadow 구현 계획

> 이전 버전 기록입니다. [현재 사용법](../../../README.ko.md) · [자료 목록](../../archive.md)

[승인된 설계](../specs/2026-12-07-coding-flow-role-model-routing-design.md)

1. 현재 base와 work 스킬을 따로 보존하고, 복원한 사본의 personal/work 핀과 원본 핀이 같은지 확인한다.
2. `model-registry.json`에 역할·유형별 매트릭스와 평가 전용 후보를 둔다. `adaptive_route.py`가 기존 실제 배정·권한 판단 뒤에만 매트릭스를 읽도록 한다. 구형 패킷, 갈라진 위험 분류, fallback, 권한 없는 후보, 실제 구현 provenance에 대한 CLI 검증을 추가한다.
3. `candidate_evidence.py`에서 승인된 파일 범위의 Git 비교를 읽고 입력과 검증 결과를 fingerprint에 묶는다. 임시 저장소에서 rename, 삭제, untracked, staged/unstaged, stale CI와 필수 검사 누락을 재현한다.
4. 스킬 진입점, 운영 문서와 HTML 그림에서 실제 배정, Shadow 추천, 로컬 평가 후보를 구분한다. 기존 Policy 4 역할과 복구 계약을 대조하고 전체 테스트, 설치 레이아웃, 독립 검토와 HTML 렌더링 결과를 기록한다.
