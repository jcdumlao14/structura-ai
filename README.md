# STRUCTURA AI

**Self-Verifying Autonomous Engineering Agent Harness**

STRUCTURA AI is an open-source agent harness for
Google's Physical-Engineering's Last Exam (PLE).

## Core design

**The LLM proposes. The tools calculate.
The verifier checks. The harness decides whether the task is complete.**

## Planned capabilities

- Project-folder inspection
- Evidence ledger and source traceability
- Engineering task planning
- Deterministic engineering calculations
- Independent verification
- Dimensional and unit validation
- Deadline-aware recovery
- Deliverable completeness checks

## Development

Python: 3.13.14

Run initial tests:

```powershell
uv run --python 3.13.14 python -m unittest discover -s tests -v
```

This project builds on Google's official PLE custom-openai sample.
See `docs/REFERENCE_CUSTOM_OPENAI.md`.

Engineering calculations and outputs require appropriate
independent verification and professional review.
