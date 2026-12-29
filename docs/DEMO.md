# Supervised demonstration

Open http://127.0.0.1:8003 and use the platform login in the protected local private/login.json file. Keep this file off screen. The only delivery target is the sandbox.

1. Select Cedar East. Confirm both agent indicators and profile versions. Open Quality and expand an attribute to find a matching review. Toggle share and count. Open RA-CEDAR-001.
2. Select Service Quality. Compare the highlight to the original text and show explicit and implicit attributes. The model confidence is uncalibrated. Expand Trace & checkpoints to identify the jobs.
3. Show the held draft and previous snapshot. Explain why a flag blocks approval. Switch to Cedar West and open RA-WEST-002 to compare same-store and sibling-store similarity. A uniqueness pass alone cannot clear a guardrail hold.
4. For a new synthetic review, use New review. For a preview without model calls select Import Excel instead and samples/Cedar.xlsx at Cedar East. Before first submission it has one valid row, one duplicate and two invalid rows. Cancel to preserve the sample. Selecting Analyse valid rows starts real work. Every row gets a separate workflow.
5. Manual review IDs must be unused within their source and store. Enter synthetic text, then Analyse review. Inspect the evidence before Generate response. Allow several minutes for provider cooldowns. Navigate away and back to demonstrate persistence.
6. The human operator checks the current text, language, reasons, similarity and validation attempts. A held response may be edited and revalidated or rejected with a reason. A specialist flag requires the corresponding role. Never override an agent hold. Only a cleared revision can be approved with a reason. After approval, verify the exact text and store in the separate Simulate publishing dialog. Cancel if anything differs. Simulation never publishes to Google.
7. Download Excel workbooks and inspect Review Summary, Attribute-Level Sentiment and Responses. Check the Review ID and delivery status. Sign out.

For a reproducible demonstration of the final controls without a cleared live draft, use `python -m tests.browser_fixture`. This is an automated UI test with intercepted API responses, independent of live agent results. Use the verification report for the observed outcomes.

Run `python -m tests.browser_fixture --demo` for an interactive Edge window. It opens the synthetic S01 analysis with a fixture banner. Click Generate response, enter a reason, approve, then confirm the simulation. This isolated example supports those controls only. Closing the window discards the example.

## Reproducing the live inputs

Only use these on a fresh deployment. Set 2026-12-29 as the review date. The existing workspace has these IDs already. Repeated inputs will conflict. Each new run consumes provider quota and outcomes will depend on history.

| Store | Review ID | Stars | Text |
|---|---|---|---|
| Cedar East | RA-CEDAR-001 | 5 | The server explained the seasonal menu clearly and the roasted pumpkin soup arrived piping hot. |
| Cedar West | RA-WEST-002 | 2 | The music was too loud for conversation. |
| Cedar East | RA-MIX-003 | 3 | I loved the crispy dosa, but the chutney was too salty. |
