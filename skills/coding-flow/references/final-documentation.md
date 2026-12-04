# Final documentation

Use this stage after all required technical reviews and rechecks have settled. The original Astra coordinator owns the handoff, applies the accepted text and delivers the Run.

## Prepare the writing request

1. Identify the target docs, reader, language and desired update from the request and project conventions. Use `draft` for new text or `revise` for existing text. Select existing docs affected by the change within the approved write scope. If there is no repository document to update, create the final delivery document in the Run evidence directory.
2. Record the accepted code candidate, allowed document paths and their baseline hashes, and an opaque document request ID. Prepare only material approved for the signed-in Antigravity account. Include relevant requirements, verified behavior, commands and test results, remaining limitations, and the allowed original excerpts. Omit secrets, account identifiers, internal locators and unrelated data. Map short target labels to real paths locally. If disclosure scope is unclear, prepare the request locally and resolve what may be shared.
3. Ask the writer to return Markdown or the source format, with the request ID and target label outside the document. For a narrow edit, ask for replacement text against an identifiable section. Preserve public identifiers, commands, figures, dates, URLs, conditions and the strength of factual claims. Include supported facts only. Ask the writer to use the given evidence and the selected writing skill, with results returned in the conversation.

## Run from the original Orca chat

4. Resolve the official `agy` executable from PATH or `~/.local/bin/agy` on the coordinator host. Use the approved, already signed-in Antigravity profile. Run the CLI from a scratch directory outside the project, with the approved request text as the value of `--print`, and these options:

   ```sh
   agy --print "<prepared request>" --model gemini-4-hydrogen-xhigh --sandbox --output-format stream-json --print-timeout 5m
   ```

   Pass the request as one literal argument. Save the JSON events and diagnostics in local Run evidence. Ask the writer for text in the response and restrict the prompt to that task. Use the signed-in account's supported authentication and the account's existing permissions.
5. For Korean drafting or editing, start the request with `/write-me` and specify the chosen mode. Antigravity reads global skills from `~/.gemini/config/skills/`. Verify the `init` event lists the requested model slug and expands `write-me` as a skill. Use the target document's existing language. For text outside the skill's Korean writing scope, apply the project's writing guide with the same model.
6. Accept a completed CLI turn with a final `result` status of `SUCCESS` and the matching request ID. Record the conversation reference, observed model and effort, skill invocation evidence and returned text. If the CLI is unavailable before submission or a failed attempt is settled, use [the Antigravity desktop handoff](#antigravity-desktop-handoff) with the same model. If status is uncertain, inspect the original conversation before sending again. The user can complete the same handoff or explicitly waive it. Report a remaining documentation blocker or waiver with the accepted code result.

## Verify and deliver

7. Match the response to the original request and confirm the accepted candidate and target document inputs are current. Verify the draft against local sources, review results and tests. Check commands, links and claims about where verification ran. Apply only the accepted text to the approved document paths, preserving unrelated edits. If a baseline changed, reconcile the affected passages first.
8. Inspect the final diff and run applicable documentation checks. If the change reaches executable examples or modifies reviewed behavior, apply the corresponding technical recheck before acceptance. Record the document paths, writing model, skill, checks and remaining issues in the final delivery.

## Antigravity desktop handoff

Open a fresh conversation outside the project in the signed-in Antigravity desktop app. Verify **Gemini 4 Hydrogen Extra High** and use the same approved request. For Korean, invoke the registered `write-me` skill and verify that it loaded in the app's activity or other observable evidence. The coordinator or an authorized desktop-capable caller returns the receipt to the original Orca Run.

Load the version-matched `orca-cli` guide before using `orca computer`. Verify capabilities and the observed window with `get-app-state`. Check the draft, model and active conversation before clicking Send once, then read the completed assistant turn separately. On macOS, the app may be on another Space. Ask before using `--restore-window`. If an authorized desktop caller is unavailable, the user can submit the prepared request in Antigravity and return the saved reply.
