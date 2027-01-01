const assert = require("node:assert/strict");
const handler = require("../api/health.js");

function response(status, data = {}) {
  return {
    status, ok: status >= 200 && status < 300,
    headers: {}, body: data,
    setHeader(key, value) { this.headers[key] = value; return this; },
    async json() { return this.body; }
  };
}
function output() {
  return {
    code: 0, headers: {}, body: null,
    setHeader(key, value) { this.headers[key] = value; return this; },
    status(code) { this.code = code; return this; },
    json(body) { this.body = body; return this; }
  };
}
(async () => {
  process.env.SUPABASE_URL = "https://example.lovable.cloud";
  process.env.SUPABASE_PUBLISHABLE_KEY = "sb_publishable_public_test";
  delete process.env.CLIPO_GITHUB_TOKEN;
  global.fetch = async () => response(200, {});
  const missing = output();
  await handler({ method: "GET" }, missing);
  assert.equal(missing.code, 200);
  assert.equal(missing.body.cloud.ready, true);
  assert.equal(missing.body.rendering.ready, false);
  assert.ok(missing.body.issues.some(issue => issue.includes("CLIPO_GITHUB_TOKEN")));

  process.env.CLIPO_GITHUB_TOKEN = "server-only-secret";
  const urls = [];
  global.fetch = async url => {
    urls.push(String(url));
    if (String(url).endsWith("/auth/v1/settings")) return response(200, {});
    if (String(url).includes("clipo-studio-export-render.yml")) return response(200, {});
    if (String(url).includes("clipo-longform-render.yml")) return response(200, {});
    throw new Error("Unexpected health check URL");
  };
  const ready = output();
  await handler({ method: "GET" }, ready);
  assert.equal(ready.body.rendering.ready, true);
  assert.equal(ready.body.rendering.short, true);
  assert.equal(ready.body.rendering.long, true);
  assert.equal(urls.length, 3);
  assert.ok(!JSON.stringify(ready.body).includes("server-only-secret"));

  const partial = output();
  global.fetch = async url => {
    if (String(url).endsWith("/auth/v1/settings")) return response(200, {});
    if (String(url).includes("clipo-studio-export-render.yml")) return response(200, {});
    return response(404, {});
  };
  await handler({ method: "GET" }, partial);
  assert.equal(partial.body.rendering.short, true);
  assert.equal(partial.body.rendering.long, false);
  assert.equal(partial.body.rendering.ready, false);

  const denied = output();
  await handler({ method: "POST" }, denied);
  assert.equal(denied.code, 405);
  assert.equal(denied.headers.Allow, "GET");
  process.stdout.write("CLIPO_HEALTH_API_OK: verifies cloud auth and both private workflows without exposing secrets\n");
})().catch(error => { console.error(error); process.exit(1); });
