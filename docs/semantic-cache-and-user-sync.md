# Semantic reuse and account list freshness

The dialogue engine already reused normalized exact inputs and an intent-level pool. It now uses conservative paraphrase similarity rather than treating every input with the same intent as interchangeable.

## Pretrained CPU model

- Runtime: [Qdrant FastEmbed](https://github.com/qdrant/fastembed), using ONNX on one CPU thread.
- Model: `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`, a pretrained multilingual sentence encoder. No per-user training or external embedding API is required.
- The first server startup downloads the model into `/models/huggingface/semantic`, persisted in the existing model-cache volume. Startup health does not wait for this download. Before the model is ready, the app continues with exact lookup and normal LLM generation.
- `SEMANTIC_CACHE_ENABLED=true` and `SEMANTIC_CACHE_THRESHOLD=0.93` are Compose defaults. Disable the feature to avoid loading the additional CPU model. Model initialization failure also leaves normal conversation available.
- At most 128 stored candidates are retrieved, and 1024 sentence vectors are held in a process-local LRU. A busy embedding worker skips the match instead of queuing conversation requests. The first comparison for a phrase costs more than subsequent cached-vector comparisons.
- Missing unique texts are now embedded together with an internal batch size of 32. Failed batches do not populate a partial vector cache. Context, negation, review and similarity guards are unchanged. See the [measured results](BOTTLENECK_RESULTS.md) for cold and warm timings with the real model.

## Conditions for reuse

The candidate must be enabled, have nonnegative preference, and match the same target node, intent, reprompt flag, prompt version and context fingerprint. That fingerprint includes interaction mode, case facts and recent conversation; it excludes only the current player wording and internal provider metadata. Every returned reply is validated against the current requested action.

Similarity is considered only for clear refusal, compliance, doubt and hang-up intents. Short acknowledgements, questions, conditions, numbers, redacted inputs, sensitive-code references and conflicting negations do not use semantic reuse. A cosine threshold is a filter, not a probability or correctness guarantee. Some valid paraphrases intentionally miss the cache and go to the LLM. The matching layer does not change intent classification, scoring or scenario transitions.

Every newly validated LLM reply, including regenerated alternatives and replies dependent on summaries, simulated messages or app checks, is archived in `dialogue_lines` with `review_status=pending`. Storage does not authorize reuse. The background judge automatically processes them using the message-mode X-APIKEY credentials, model and configured failover order. Admins only inspect decisions, model, reason, attempt count and eligibility percentages under Scenarios → Saved LLM replies. No manual approval is required. The optional existing admin API remains available for maintenance.

The worker claims one durable database job on alternating reply/Rasa turns, separated by 15 seconds per process with `FOR UPDATE SKIP LOCKED`, a 120-second lease and a token guarding stale completions. It releases database locks before the external request. Requests have up to 30 seconds total (also capped by `XAPIKEY_TIMEOUT_SECONDS`) and up to 20 seconds per model, without changing foreground request timeouts. API errors, invalid JSON and uncertain verdicts retry after five minutes, at most three attempts; exhausted or interrupted final attempts are excluded automatically. `LINE_REVIEW_ENABLED=false` disables processing. Missing message credentials leave pending rows excluded from reuse.

Each judge sees a bounded masked snapshot of the actual generation context, not API keys or private OTP bodies. It must return the complete versioned set of 15 atomic Boolean reply checks and an approved/rejected/uncertain decision. Approval requires every criterion to pass plus current technical checks. Criteria, grounded context and step checks cover response relevance, contradictions, unimplemented screens, unsupported facts, dangling promises and wrong endings. Candidate/dialogue text is explicitly untrusted. AI judgments are fallible; tests of workflow do not establish real-model evaluation accuracy.

AI decisions record model, reason, exact/semantic scope and timestamp; feedback, prompt and active scenario version are rechecked before committing approval. Context-dependent replies always have exact scope. Context-free replies may receive semantic scope. Exact-scope rows cannot enter semantic lookup. A failure to persist the archive does not lose the current valid reply.

Pending and rejected rows are excluded from automatic lookup. Approved contextual rows require an exact normalized player input and identical full context fingerprint; semantic matching remains disabled for these contexts. Legacy rows retain their previous technical checks and are not labelled human-approved. Missing fingerprints, unknown intents, outdated prompts, disabled rows and negative preference remain blockers. A repeated generation with the same text, node, intent, reprompt, input key and context is deduplicated; the same wording in a different context has an independent row and review decision. Archiving does not increment historical reuse counts.

A failed archive write does not discard the valid generated reply. Storage adds no LLM request; automated review adds bounded message-model API usage in the background. Old conversation history is not automatically backfilled into the reuse library because its original prompt/context keys may be missing. Negative feedback and regeneration still lower preference independently of admin approval.

No Qdrant service, vector database, training table or new account table is added. The existing `dialogue_lines` table stores masked player samples, context hashes, review status and reviewer metadata; the existing `call_turns.line_source` constraint also accepts semantic reuse.

## Account list

The admin list refreshes when opened, every 30 seconds while visible, when the tab becomes visible again, and when the window regains focus. It stops polling outside the users view. Manual refresh and filters still work. The detail panel receives refreshed counts without scrolling or erasing an unfinished lock/unlock reason. Updates show the last retrieval time and current website origin.

Successful registration already commits both the account and login session. Registration now records `last_login_at` too. This timestamp means login, not online presence. The API list sends `Cache-Control: no-store`.

Localhost and the public VPS use different databases. Reloading does not synchronize those databases. An account registered on one server is not expected in the other server's admin list. Check the origin printed above the table before investigating missing users.

## Verification

```bash
python -m pytest backend/tests/test_semantic_cache.py backend/tests/test_line_generator.py backend/tests/test_service_status.py -q
docker exec scam-arena python backend/tools/check_user_management.py
docker exec scam-arena python backend/tools/check_semantic_cache.py
docker exec scam-arena python backend/tools/check_line_library.py
```

These integration tools create and remove disposable databases. The semantic check uses the real local model, mocks only LLM generation and confirms that negation, changed facts, memory and downvoted lines cannot reuse an earlier reply.

For production account investigation, this command is read-only and does not print keys, password hashes or conversation contents:

```bash
docker exec scam-arena python backend/tools/check_user_store.py --username USERNAME
```

No account deletion, database merging or reset is required for these changes.


## Task-specific CheckEval adaptation

The implementation follows the decomposed Boolean-question approach in [CheckEval](https://arxiv.org/abs/2403.18771), with application-specific fixed questions in `backend/app/arena/checkeval.py`. This is an adaptation, not a reproduction of the paper's checklist-generation pipeline, benchmark scores or human validation. No numerical score compensates for a failed critical check. Displayed passed/total counts are diagnostic, not calibrated probabilities.

Reply evaluation now has 15 narrow checks covering facts, notifications, actual app observations, negation, repetitions, step boundaries, endings and answerable handoffs. Old AI verdicts from another checklist version are excluded from cache and requeued. The database retains the version, individual binary answers, count and evaluator metadata.

Rasa sample evaluation has 10 separate checks and proposes one intent without seeing the old label. It preserves the exact filtered original utterance and captures the original preceding caller line, prior turns and requested action. Context-dependent short acknowledgements are excluded from a text-only training corpus if the intent would be ambiguous without the caller. Unknown, private, malformed and uncertain samples do not enter training. Errors and uncertainty retry at most three times, then the sample is skipped. File leases and source signatures reject late results and recover after interruption. API requests never hold the workspace lock.

`RASA_CHECKEVAL_ENABLED=true` enables automatic collection and labeling with the existing message key/model. Reply and Rasa jobs share a single sequential scheduler to avoid doubling background API concurrency. Rasa samples have stable approximately 80/20 speaker-based assignment; existing split locks are preserved. The export removes normalized overlaps and conflicting labels across splits, excludes repository training/evaluation phrases, and writes `checkeval-candidate.json` only as ready when both groups contain reviewed unique samples. Exported batches and live Rasa models are never overwritten by this worker. The existing train-and-compare pipeline must validate a candidate before any future live model promotion; passing CheckEval alone is not evidence that retraining improved recognition.

The Rasa admin page is a read-only audit view with automatic 30-second refresh while visible, labels, judge model and per-question answers. Existing admin maintenance endpoints remain available, but no manual action is required for normal collection, review or split assignment.

Tests use deterministic fixtures and mocked evaluators to validate workflow and leakage guards. They do not establish the real judge's accuracy in Vietnamese.


## Compact global reply catalog

New account names use the original 3–32 ASCII character policy: letters, digits, period, underscore and hyphen, without accents or spaces. The registration page explains this with examples. Existing accounts and sessions are not modified.

Scenarios → All LLM replies opens a four-column compact table across every scenario version, including historical and archived versions. The admin-only `/api/arena/admin/lines` endpoint performs literal substring search, scenario/state filtering and bounded pagination (50 rows by default, at most 100). Only summary fields are sent for the list. Opening a row loads full text and the evaluation checklist from the admin-only detail endpoint. Original context snapshots and hashes are never included. Trigger samples are masked before display. Historical versions are marked in detail and are not considered reusable merely because a prior evaluation approved them.

Danh sách câu LLM có cột thời gian tạo, hiển thị ngày và giờ Việt Nam (UTC+7), không tăng chiều cao dòng.


Post-call conversation improvement uses a durable `conversation_reviews` queue. The editor uses the message model; the critic uses a different actual model with the same message credential. It samples at most one completed conversation per scenario per day, at most three attempts. No transcript is sent while holding database locks. Foreground calls never await this worker. Old calls or regenerated turns without a trustworthy per-turn `review_trace` are marked incomplete and cannot auto-publish.

Editing and critique explicitly use a bounded 45-second background API budget (20 seconds per model), separate from the foreground gateway timeout. Critic preference follows message model order, excluding the actual editor. A critic-stage retry reuses the stored editor proposal, revalidates it and runs a fresh independent critique; it does not treat the previous incomplete critique as approval. Technical failures retain sanitized reason codes and phase, and retry exhaustion adds a termination marker rather than overwriting the cause. Admin reports distinguish technical processing failure from a failed content review. The three-attempt limit applies per job; requesting a new revision creates a separate linked job. Legacy reports can show the last specific cause when it survives in attempt history.

New reply regenerations retain the original `review_trace` and atomically append each superseded response to `call_turns.reply_revisions` under the existing session/turn lock. The current `bot_reply_text` remains the final selected response; transcript reports expose the prior versions separately, and editor/critic prompts must not treat those alternatives as consecutive spoken turns. When available, the archived generated line's context is retained as `selected_reply_context`. A successful replacement lowers the previous generated line's preference and raises the latest line above its predecessor (bounded at 100), without granting review approval or relaxing cache eligibility. Stale/failed requests do not change history or preferences. Legacy missing contexts are not fabricated or automatically reconstructed.

This release can automatically edit stage opening/fallback wording and objectives only. Facts, branches, requested actions, scoring, truth class and actor identity are protected. Findings requiring application/data/graph changes stay in reports. All edits must cite a real turn, pass schema/fact/action/persona checks over 12 deterministic cases, pass every frozen core criterion, and pass a distinct-model critique. Publication uses immutable versions and an active-version check; past sessions stay pinned.

The editor may propose one supplementary question. It is evaluated later, never for its own patch, using three proposed examples plus 18 fixed reference controls. Passing activates an additive criterion for future jobs; the 12 core criteria cannot be removed or weakened. This is preliminary calibration rather than a benchmark-backed accuracy guarantee. Reports show actual models, evidence, changes, frozen rubric hash, critic results, publication and calibration outcomes under admin call review. `CONVERSATION_REVIEW_ENABLED` disables the feature; `CONVERSATION_REVIEW_CRITIC_MODEL` optionally sets the critic preference.

Admin call review now has a dedicated **AI sửa kịch bản** tab. It defaults to published edits, with compact paginated rows and status/title filters. Detail views include the masked original conversation, evidence and before/after changes, the independent critic's model, decision, individual criteria and timing, and retry/revision history. Older reports can read the original turns when no stored transcript snapshot exists; missing trace data is explicitly excluded from re-editing. The list endpoint returns summaries only; transcript and report payloads require the admin-only detail endpoint.

**Yêu cầu AI sửa lại** accepts a masked comment and queues a new child report without overwriting the original. It uses the current active scenario document while retaining the original conversation document and transcript for context, and runs the same deterministic gates and distinct-model critic. A scenario lock, expected-version check and pending-job guard prevent duplicate requests or silently applying feedback to a changed baseline. These explicitly requested revisions bypass the daily automatic sampling limit but still run in the background with the same maximum three attempts. The page refresh button fetches updated progress; it does not poll continuously.
