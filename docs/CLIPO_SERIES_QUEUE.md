# Clipo series render queue

The series queue is a local SQLite long-form orchestration workflow with an executable worker. It is not yet a hosted scheduler and it does not publish to social platforms.

## Lifecycle

1. Plan 3–100 episodes with `plan-series`.
2. Attach a validated 450–1500 word script to each LONG episode. The script must contain at least three editorial chapters.\n3. A named reviewer explicitly approves each episode for rendering.
4. Enqueue with a stable idempotency key. Repeating the same request returns the existing job; reusing the key for another episode is rejected.
5. The local worker only claims episodes whose planned date is due, using a 30–3600 second lease. It verifies the approved script SHA-256 before rendering. The returned lease token is required for completion or failure.
6. A failed attempt is requeued until the configured 1–5 attempt limit is exhausted. An expired lease is recovered using the same bounded retry rule.
7. A completed MP4 enters `RENDERED_PENDING_REVIEW`. A named human must approve it for private staging or request revision.
8. No queue state triggers public upload or publication.

## CLI example

```bash
python scripts/clipo_cli.py plan-series --series "Finance hebdo" --project-id PROJECT_UUID --topics-file topics.txt --start-date 2027-01-05 --cadence-days 7 --format long
python scripts/clipo_cli.py attach-series-script --project-id PROJECT_UUID --episode-id EPISODE_UUID --script approved-script.md\npython scripts/clipo_cli.py approve-series-episode --project-id PROJECT_UUID --episode-id EPISODE_UUID --reviewer "Editorial reviewer"
python scripts/clipo_cli.py queue-series-render --project-id PROJECT_UUID --episode-id EPISODE_UUID --idempotency-key "episode-uuid-v1"
python scripts/clipo_cli.py run-series-worker --worker-id "render-worker-1" --output-root output/series

python scripts/clipo_cli.py review-series-render --project-id PROJECT_UUID --job-id JOB_UUID --reviewer "Editorial reviewer" --approve
```

The worker runs the 16:9 long-form renderer itself, writes the MP4 and QA sidecars under the output root, then attaches the MP4 path to the job as `RENDERED_PENDING_REVIEW`. For manual workers, the `claim-series-render`, `complete-series-render` and `fail-series-render` commands remain available. A failed render is requeued within the bounded attempt count; do not retry by creating a new idempotency key.

## MCP tools

The same operations are exposed through `clipo_attach_series_script`, `clipo_run_series_worker`, `clipo_approve_series_episode`, `clipo_queue_series_render`, `clipo_claim_series_render`, `clipo_complete_series_render`, `clipo_fail_series_render`, and `clipo_review_series_render`.

## Security and operational limits

- Every operation after planning is scoped to the supplied project ID.
- A render job cannot be enqueued until a named human approves the episode.
- Worker completion/failure requires the current lease token; stale or cross-project tokens are rejected. The worker stores outputs under a hashed project directory and verifies the approved script checksum.
- Retries are bounded and expired claims are recoverable.
- Artifacts remain pending human review; `APPROVED_PRIVATE` is a review state, not a platform upload.
- The current implementation is a local SQLite queue and local long-form worker. A production SaaS rollout still needs a hosted durable queue, authenticated worker service, cloud storage artifact binding, operational monitoring and a tested Studio integration. SHORT episodes are not yet supported by this worker.
