# Clipo series render queue

The series queue is a local SQLite orchestration primitive. It is not a hosted scheduler and it does not publish to social platforms.

## Lifecycle

1. Plan 3–100 episodes with `plan-series`.
2. A named reviewer explicitly approves each episode for rendering.
3. Enqueue with a stable idempotency key. Repeating the same request returns the existing job; reusing the key for another episode is rejected.
4. A worker claims the next queued job with a 30–3600 second lease. The returned lease token is required for completion or failure.
5. A failed attempt is requeued until the configured 1–5 attempt limit is exhausted. An expired lease is recovered using the same bounded retry rule.
6. A completed MP4 enters `RENDERED_PENDING_REVIEW`. A named human must approve it for private staging or request revision.
7. No queue state triggers public upload or publication.

## CLI example

```bash
python scripts/clipo_cli.py plan-series --series "Finance hebdo" --project-id PROJECT_UUID --topics-file topics.txt --start-date 2027-01-05 --cadence-days 7 --format long
python scripts/clipo_cli.py approve-series-episode --project-id PROJECT_UUID --episode-id EPISODE_UUID --reviewer "Editorial reviewer"
python scripts/clipo_cli.py queue-series-render --project-id PROJECT_UUID --episode-id EPISODE_UUID --idempotency-key "episode-uuid-v1"
python scripts/clipo_cli.py claim-series-render --worker-id "render-worker-1"
python scripts/clipo_cli.py complete-series-render --project-id PROJECT_UUID --job-id JOB_UUID --lease-token LEASE_TOKEN --artifact-path "output/review.mp4"
python scripts/clipo_cli.py review-series-render --project-id PROJECT_UUID --job-id JOB_UUID --reviewer "Editorial reviewer" --approve
```

For a failed render, use `fail-series-render` with the exact job ID and lease token. Do not retry by creating a new idempotency key.

## MCP tools

The same operations are exposed through `clipo_approve_series_episode`, `clipo_queue_series_render`, `clipo_claim_series_render`, `clipo_complete_series_render`, `clipo_fail_series_render`, and `clipo_review_series_render`.

## Security and operational limits

- Every operation after planning is scoped to the supplied project ID.
- A render job cannot be enqueued until a named human approves the episode.
- Worker completion/failure requires the current lease token; stale or cross-project tokens are rejected.
- Retries are bounded and expired claims are recoverable.
- Artifacts remain pending human review; `APPROVED_PRIVATE` is a review state, not a platform upload.
- The current implementation is a local SQLite queue. A production SaaS rollout still needs a hosted durable queue, authenticated worker service, cloud storage artifact binding, operational monitoring and a tested Studio integration.
