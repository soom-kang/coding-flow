# Policy 5 shadow implementation plan

> 이전 버전 기록입니다. [현재 사용법](../../../README.ko.md) · [자료 목록](../../archive.md)

[Approved design](../specs/2026-12-07-adaptive-model-router-design.md)

Extend both existing skills using Python's standard library. Keep native scheduling, provider authentication and all remote state outside the recommendation path.

1. Archive the base and work Policy 4 entries. Test relative links and legacy role, recovery and browser contracts. Select the archive before creating or resuming a Run.
2. Implement `quota_observation.py` and `adaptive_route.py`. Pin the installed rules and registry, compare the baseline with an advisory recommendation, and retain bucket, scope, reset and freshness semantics. Exercise first assignment, uncertain starts, forced downgrade attempts and required gates.
3. Implement offline resource admission and a bounded draft adapter with an injected transport. Use the two installed model tags as unvalidated candidates. Test resource changes, contention, process loss, quarantine and invalid completions without loading either model.
4. Run the helpers from their packaged layout. Exercise personal and work entry scenarios, run the full unittest suite, review the frozen changes independently, and record the actual evidence and outstanding live checks. Preserve the existing distribution and Git history.
