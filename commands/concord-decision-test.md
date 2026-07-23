Run a Concord decision-point self test.

Use this command to verify that the main session pauses at DP1, DP2, DP3, and DP4 instead of running the lifecycle straight through.

Expected behavior:

- The orchestrator states the current phase.
- It identifies the next required confirmation.
- It does not spawn the next role until the user confirms.
- It records the decision in the requirement metadata document when a focused requirement exists.
