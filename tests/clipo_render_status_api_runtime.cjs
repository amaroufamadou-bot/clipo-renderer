const assert = require("node:assert/strict");
const handler = require("../api/clipo-render-status.js");
const workspaceId = "11111111-1111-4111-8111-111111111111";
const projectId = "22222222-2222-4222-8222-222222222222";
const jobId = "33333333-3333-4333-8333-333333333333";
const userId = "44444444-4444-4444-8444-444444444444";
process.env.SUPABASE_URL = "https://project.lovable.cloud";
process.env.SUPABASE_PUBLISHABLE_KEY = "sb_publishable_test";
process.env.CLIPO_GITHUB_TOKEN = "server-only-token";

function response(status, data = null, headers = {}) {
  const body = typeof data === "string" ? data : JSON.stringify(data);
  return {
    status, ok: status >= 200 && status < 300,
    headers: { get: key => headers[key.toLowerCase()] || null },
    async text() { return body; },
    async json() { return data; }
  };
}
function makeRes() {
  return {
    code: 0, headers: {}, body: null,
    setHeader(key, value) { this.headers[key] = value; return this; },
    status(code) { this.code = code; return this; },
    json(body) { this.body = body; return this; }
  };
}
function request(format = "short", runId = "") {
  return {
    method: "GET",
    url: "/api/clipo-render-status?jobId=" + jobId + "&workspaceId=" + workspaceId + "&projectId=" + projectId + "&format=" + format + (runId ? "&runId=" + runId : ""),
    headers: { authorization: "Bearer user-session-token" }
  };
}
function supabase(url) {
  if (url.endsWith("/auth/v1/user")) return response(200, { id: userId });
  if (url.includes("/rest/v1/workspace_members")) return response(200, [{ workspace_id: workspaceId }]);
  if (url.includes("/rest/v1/projects")) return response(200, [{ id: projectId }]);
}
(async () => {
  let githubRun = { id: 98765, display_title: "Clipo Studio short " + jobId, status: "queued", conclusion: null, html_url: "https://github.com/run/1" };
  let objectExists = false;
  let signedUrl = "/storage/v1/object/sign/artifacts/" + workspaceId + "/" + projectId + "/" + jobId + "/clipo-video.mp4?token=download-token";
  let calls = [];
  global.fetch = async (url, options = {}) => {
    const target = String(url); calls.push({ target, method: options.method || "GET" });
    if (target.startsWith("https://project.lovable.cloud")) {
      if (options.method === "HEAD") return response(objectExists ? 200 : 404, "", { "content-length": "123456" });
      if (target.includes("/rest/v1/assets?select=")) return response(200, objectExists ? [{ id: jobId, name: "clipo-short-" + jobId.slice(0, 8) + ".mp4", storage_bucket: "artifacts", storage_path: workspaceId + "/" + projectId + "/" + jobId + "/clipo-video.mp4", mime_type: "video/mp4", size_bytes: 123456 }] : []);
      if (target.includes("/rest/v1/assets?on_conflict=id")) return response(201, [{ id: jobId, name: "clipo-short-" + jobId.slice(0, 8) + ".mp4", storage_bucket: "artifacts", storage_path: workspaceId + "/" + projectId + "/" + jobId + "/clipo-video.mp4", mime_type: "video/mp4", size_bytes: 123456 }]);
      if (target.includes("/storage/v1/object/sign/artifacts/")) return response(200, { signedURL: signedUrl });
      return supabase(target);
    }
    if (target.includes("/actions/runs/98765")) return response(200, githubRun);
    if (target.includes("/actions/runs/")) return response(200, { ...githubRun, display_title: "Not this job" });
    if (target.includes("/actions/workflows/")) return response(200, { workflow_runs: githubRun ? [githubRun] : [] });
    throw new Error("Unexpected URL " + target);
  };

  const queued = makeRes();
  await handler(request(), queued);
  assert.equal(queued.code, 200);
  assert.equal(queued.body.status, "queued");

  githubRun.status = "in_progress";
  const running = makeRes();
  await handler(request(), running);
  assert.equal(running.body.status, "rendering");
  assert.equal(running.body.runId, 98765);

  githubRun.status = "completed";
  githubRun.conclusion = "failure";
  const failed = makeRes();
  await handler(request(), failed);
  assert.equal(failed.body.status, "failed");

  githubRun.conclusion = "success";
  const missing = makeRes();
  await handler(request(), missing);
  assert.equal(missing.body.status, "artifact_missing");

  objectExists = true;
  const ready = makeRes();
  await handler(request("short", "98765"), ready);
  assert.equal(ready.body.status, "ready");
  assert.equal(ready.body.downloadUrl, "https://project.lovable.cloud" + signedUrl + "&download=clipo-short.mp4");
  assert.equal(ready.body.sizeBytes, 123456);
  assert.equal(ready.body.asset.storageBucket, "artifacts");
  assert.equal(ready.body.asset.mimeType, "video/mp4");
  assert.equal(ready.body.assetRegistered, true);
  assert.ok(calls.some(call => call.target.includes("/rest/v1/assets?select=")));
  assert.ok(calls.some(call => call.method === "HEAD"));
  assert.ok(calls.some(call => call.method === "POST"));

  const long = makeRes();
  githubRun = { display_title: "Clipo Studio long " + jobId, status: "in_progress", conclusion: null };
  await handler(request("long"), long);
  assert.equal(long.body.status, "rendering");
  assert.ok(calls.some(call => call.target.includes("clipo-longform-render.yml")));

  const noMember = makeRes();
  global.fetch = async url => {
    const target = String(url);
    if (target.endsWith("/auth/v1/user")) return response(200, { id: userId });
    if (target.includes("/rest/v1/workspace_members")) return response(200, []);
    throw new Error("Must not query GitHub for a non-member.");
  };
  await handler(request(), noMember);
  assert.equal(noMember.code, 403);

  const invalid = makeRes();
  await handler({ ...request(), url: "/api/clipo-render-status?jobId=bad" }, invalid);
  assert.equal(invalid.code, 400);

  const wrongMethod = makeRes();
  await handler({ method: "POST", headers: {} }, wrongMethod);
  assert.equal(wrongMethod.code, 405);
  process.stdout.write("CLIPO_RENDER_STATUS_RUNTIME_OK: authorization, queued/running/failed/ready states, private MP4 URL, format routing\n");
})().catch(error => { console.error(error); process.exit(1); });
