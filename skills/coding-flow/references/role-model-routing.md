# Role-specific model recommendations

The coordinator records a task type after classifying the approved scope. The [registry](model-registry.json) owns the recommendation tuples. Use the [router's effective route](adaptive-router.md) to resolve an eligible first assignment under the pinned workflow policy. `shadow` records recommendations. `balanced` can apply eligible UI/UX, implementation, test-code and documentation recommendations after native preflight. Browser QA and the required fresh Astra xhigh review follow their own policy.

## Tasks and conditions

For schema 1, set `task.task_type` to a type below. Keep `task.risk` and the existing `change_class` fields. Set `task.bounded_check=true` only for an established, narrow change with a deterministic check. Missing types retain the previous recommendation. An unknown type is recorded as such. For R3 implementation use at least Sol xhigh. Use Astra xhigh for difficult, structural, authentication/authorization/billing or high-impact operations work. An R4 Task classified as normal holds under the existing baseline.

| Task role | Types | Proposed model and effort |
| --- | --- | --- |
| Design | `simple_change` | Inline coordinator for R0/R1 with a bounded check and no Opus-only requirement. |
| Design | Regular or complex design | Existing Opus 5.5 high/xhigh and same-effort Astra on confirmed scoped denial. Pass the approved design effort. |
| UI/UX | `screen_design`, `component_states` | Sonnet 5.5 high. |
| UI/UX | `system_ui_contract` | Astra 6.2 high. |
| Implementation | `simple_bug`, `single_function`, `css_adjustment` | Sol 6.2 medium within the risk floor. |
| Implementation | `crud_api`, `helm_kubernetes_config` | Sol 6.2 high. A bounded, deterministic check permits medium. |
| Implementation | `frontend`, `backend`, `complex_feature` | Sol 6.2 high for general work and xhigh for complex features. |
| Implementation | `structural_refactor`, `auth_billing_permissions`, `kubernetes_operations` | Astra 6.2 xhigh. |
| Test code | `unit_test`, `crud_test`, `component_test` | Sol 6.2 medium. Alternatives are Sol high for unit/CRUD and Sonnet high for component tests. |
| Test code | `test_case_draft`, `mock_fixture` | Haiku 5.5 medium for cases and Luna 6 medium for fixtures. Sol 6.2 medium is the alternative. |
| Test code | `integration_test`, `e2e_test_code` | Sol 6.2 high for integration and Sonnet 5.5 high for E2E code, with the other as alternative. |
| Test code | `security_concurrency_test` | Astra 6.2 high or xhigh for R3/R4 or `critical_invariants=true`. Opus high can be listed for comparison with access evidence. A critical test keeps its baseline when no suitable suggestion is available. |
| Documentation | `readme`, `korean_document` | Haiku 5.5 medium. Apply `write-me` for Korean. |
| Documentation | `api_specification`, `architecture_document` | Terra 6.1 medium for API specifications with Sol 6.2 medium as alternative. Sol 6.2 medium for architecture. |
| Documentation | `final_document_validation` | Coordinator. |

Use exact agent, model, effort, host and account capability evidence for this task's data scope. An ineligible primary may expose an approved alternative. If no option is eligible, record the native baseline or a required hold. For a candidate using a different provider, record explicit scope and destination approval before applying the recommendation. Catalog membership alone supplies no such capability evidence. E2E test code leaves the separate Browser QA gate applicable to changed browser behavior.

## Reviewer provenance

For `role=independent_review`, use `task_type=candidate_review`. Set `task.candidate_fingerprint` and `task.candidate_paths` from the independent frozen manifest. Supply `task.review_evidence` with the same `candidate_fingerprint` and a `contributors` array from the coordinator's accepted integration record. Each surviving contributor needs:

- `run_id`, `task_id`, and `dispatch_id` of the original writer.
- `session_id`, `observed_model`, `observed_effort`, and `receipt_verified: true` from trusted provider evidence.
- `candidate_fingerprint`, `accepted_paths` from the accepted delta, and the nonempty `surviving_paths`. Survivors must be present in both the accepted paths and the frozen candidate paths. Omit work fully replaced in the final candidate.

Use fresh Astra high for Sol or Sonnet work, and fresh Opus high for Astra work with `cross_provider_review_approved: true` and a matching destination capability. R3/R4 or `critical_invariants: true` raises the recommendation to xhigh. If any verified surviving writer used Astra, the Opus recommendation applies with the same cross-provider gate. For other mixed or unknown provenance, use the baseline fresh Astra xhigh. A mismatching evidence fingerprint holds the recommendation and requires the existing candidate recheck. The actual review Task remains subject to the original fresh-session and read-only rules.

## Evaluation candidates

File summaries (`file_summary`), CHANGELOG (`changelog`) and commit message drafts (`commit_message`) may record Qwen 4B as an evaluation candidate. Screenshot explanations (`screenshot_description`) may record MiMo 9B and the proposed Gemma 12B, and a single-function implementation may record MiMo 9B. Gemma's installed tag and image capability require verification. These entries have no native candidate tuple or launch authorization. The manual local plan covers only the pinned [Qwen log-summary procedure](local-runtime.md).
