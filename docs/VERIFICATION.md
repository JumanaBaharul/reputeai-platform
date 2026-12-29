# Integration verification · 29 December 2026

## Test boundary

Windows, Python 3.12, PostgreSQL on 55432, Alembic 001, FastAPI on 8003, Vite on 5175, Edge via Playwright. ReviewLens on 8001 and ReplyGuard on 8002 were running their original standalone code. Both health responses reported configured models and database availability. ReplyGuard reported pgvector 1.0.0 and a cached encoder. Both delegated store requests succeeded. The platform used only HTTP to access agent data. The three repository contract copies had equal SHA-256 hashes.

## Real API and model runs

Synthetic manual reviews only. ReviewLens reported openai/gpt-oss-120b and lens-4. ReplyGuard reported openai/gpt-oss-20b and guard-5. Similarity came from the agent's multilingual E5 small encoder. The active policy threshold was 0.90. No offline provider replacements were used in these workflows.

| Review | Trace | Analysis | ReplyGuard observation |
|---|---|---|---|
| RA-CEDAR-001 | 230290ee-c36a-4a67-8d19-dcfe5a85191e | Positive, four attributes | Three attempts. Incomplete reply and repetition at 0.90018 maximum. Browser edit rechecked and held at 0.93887. |
| RA-WEST-002 | 541b2914-c38d-4f06-9487-7a19b4ef734d | Negative, Ambience | Three attempts. Revision 2 passed uniqueness across 11 comparisons, with 0.89356 same-store and 0.85660 other-store. Incomplete reply and specialist hold remained. |
| RA-MIX-003 | 8e4e22fd-141d-42a9-b655-3be31cabb251 | Mixed, Taste and Food Quality | Three attempts. Held for repetition at 0.95277. First edit at 0.90621 remained above 0.90. A second edit was accepted as job 5425ddc896964f55bf2fd0d8f776a981 and deferred by DAILY_LIMIT. |

**Live gate remains open.** All three completed draft jobs returned blocked results. No human decision or sandbox success was recorded on the live agents. No Google calls were made. The mixed job reported its next check for 29 December at 08:07:57 UTC, which is 13:37:57 IST. This is a scheduled quota check, with no guarantee of renewed capacity. ReputeAI defers polling to the reported time and retains the existing job ID. Health readiness indicates configuration and reachability only. Check workflow status before starting more model work.

The first run stopped at analysed before an explicit resume. Replayed start and resume keys resolved to the same workflow. Both owner jobs retained the trace. The West run survived a platform process restart in retry_wait with the same ReplyGuard job 9f7da3a0de8d401eb1afef3e19e8ffb4 and ReviewLens job 7a08bf85c0bd44be80689d22b7488941. No additional analysis was submitted on edit. The agent reserves provider capacity between requests. A full retry cycle can take over five minutes.

scripts/check_integration.py checks the registered cases over HTTP for agreement of canonical digest, review ID, scope, trace and Unicode evidence. It retrieves each ZIP and checks the first ID and ordered headers against the contract. The West and East cases returned two owner workbooks with Review Summary (13 columns), Attribute-Level Sentiment (11) and Responses (11). Blocked sandbox requests returned 409 and live mode 422 with no version change. Anonymous listing returned 401 and out-of-scope listing returned 403.

## Automated evidence

- Twelve offline pytest cases passed. Coverage includes the six contract examples, replay after a timeout, a serialized workflow restart, outage after job acceptance, quota scheduling, identity and evidence mismatch, profile divergence, denial, CSRF, logout, membership change, sandbox-only dispatch, duplicate dispatch prevention and workbook preview.
- Ruff lint and format checks, pip check, ESLint, strict TypeScript and Vite build passed. TestClient emitted a Starlette deprecation warning and Vite warned about Lucide client directives.
- Edge passed tests/browser.py on both 8003 and 5175. Verified login, keyboard evidence selection, scoped navigation, Tamil input, Excel preview, download and logout. Checked horizontal overflow at 320, 640, 768, 1024 and 1440 CSS pixels. Screenshots are local under artifacts/. No manual screen-reader or formal accessibility sign-off.
- tests/browser_fixture.py passed with intercepted API responses. It checked disabled approval before a reason, no early dispatch, explicit approval, cancelled confirmation, confirmed simulation and the sandbox status. This is simulated UI evidence only. The Python workflow test separately checked that simulation leaves Google status Pending and published_at null.

## Remaining limits

The shared contracts do not guarantee reliable natural-language coverage. These few reviews do not estimate model accuracy. Profile comparison is read-only. The platform does not synchronize edits to common profiles or revise original review content. Per-workflow exports preserve owner workbook formats. A fresh isolated database deployment and live bulk fan-out were not tested. Original agent repositories remain separate deliverables.
