# Round 7 root-cause status

## Resolved

1. Review task extraction no longer takes `text[-900:]`. LongMemEval rows are split at the last `Question:`/`Short Answer:` boundary; Personalized rows use the original `current_message` column and separate history/persona context.
2. Blind files now use random IDs and omit sample ID, source, split, origin, Gold, and model predictions. Admin mapping retains those fields separately.
3. Missing historical predictions are explicitly `NOT_AVAILABLE`; Agents rows retain available Candidate S prediction and taxonomy in admin mapping only.
4. A backward-compatible internal `RuntimeContext` reaches the LY classifier boundary in a simulated integration test. It preserves UNKNOWN semantics and does not change RunRequest V1.0 or official V5 behavior.

## Needs human decision

- LongMemEval IF Gold remains **pending adjudication**, not confirmed wrong. The anomalous positive rates and benchmark wrapper are documented, but labels are unchanged.
- Personalized IF rows are ready for two-person adjudication.
- 15 Agents rows remain pending decisive runtime tool/permission evidence. Their old Gold is unchanged.

## Evidence counts

- Prepared records: 120
- Complete current-task recovery: 120
- IF records ready for adjudication: 105
- Records missing decisive runtime evidence: 15

## Runner status

Real Runner execution was not available. The smoke result is a simulated LY integration test plus static schema inspection. Tools and attachments reach the new internal LY boundary in simulation, but are **not** provided by the frozen Runner request and are not consumed by official V5.

## Model pilot status

A five-dimension CPU pilot ran under grouped OOF protocol.
The pilot is not an eight-dimension promotion result and cannot be compared directly to historical 0.7491.
