const assert = require("node:assert/strict");
const handler = require("../api/health.js");

function response() {
  return {
    code: 0, headers: {}, body: null,
    setHeader(key, value) { this.headers[key] = value; return this; },
    status(code) { this.code = code; return this; },
    json(body) { this.body = body; return this; }
  };
}

(async () => {
  process.env.SUPABASE_URL = "https://example.supabase.co";
  process.env.SUPABASE_PUBLISHABLE_KEY = "sb_publishable_public_test";
  delete process.env.CLIPO_GITHUB_TOKEN;
  const notReady = response();
  handler({ method: "GET" }, notReady);
  assert.equal(notReady.code, 200);
  assert.equal(notReady.body.cloud.ready, true);
  assert.equal(notReady.body.rendering.ready, false);
  assert.equal(notReady.body.rendering.short, false);

  process.env.CLIPO_GITHUB_TOKEN = "server-only-secret";
  const ready = response();
  handler({ method: "GET" }, ready);
  assert.equal(ready.code, 200);
  assert.equal(ready.body.rendering.ready, true);
  assert.equal(ready.body.rendering.long, true);
  assert.ok(!JSON.stringify(ready.body).includes("server-only-secret"));

  const denied = response();
  handler({ method: "POST" }, denied);
  assert.equal(denied.code, 405);
  assert.equal(denied.headers.Allow, "GET");
  process.stdout.write("CLIPO_HEALTH_API_OK: safe readiness flags, no secret disclosure, GET-only contract\n");
})().catch(error => { console.error(error); process.exit(1); });
