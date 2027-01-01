const assert = require("node:assert/strict");
const handler = require("../api/clipo-render.js");

const workspaceId = "11111111-1111-4111-8111-111111111111";
const projectId = "22222222-2222-4222-8222-222222222222";
const assetId = "33333333-3333-4333-8333-333333333333";
const userId = "44444444-4444-4444-8444-444444444444";
process.env.SUPABASE_URL = "https://project.supabase.co";
process.env.SUPABASE_PUBLISHABLE_KEY = "public-test-key";
process.env.CLIPO_GITHUB_TOKEN = "server-only-github-token";

function response(status, data) {
  return {
    status,
    ok: status >= 200 && status < 300,
    async json() { return data; },
    async text() { return typeof data === "string" ? data : JSON.stringify(data || {}); }
  };
}
function makeRes() {
  return {
    code: 200, headers: {}, body: null,
    setHeader(name, value) { this.headers[name] = value; return this; },
    status(code) { this.code = code; return this; },
    json(value) { this.body = value; return this; }
  };
}
function makeBrief() {
  return {
    clipoExportVersion: 1,
    format: "short",
    title: "Budget personnel expliqué",
    hook: "Voici ce qu'il faut comprendre avant de préparer un budget personnel.",
    cta: "Abonne-toi pour la suite.",
    voice: "documentary",
    visual: "Motion design éditorial",
    scenes: [{
      text: "Commence par noter tes revenus, puis classe les dépenses fixes et variables. Compare ensuite les montants pour identifier les économies possibles et construire une réserve adaptée à tes objectifs.",
      visualPrompt: "Un carnet budgétaire vu de dessus.",
      transition: "cut",
      duration: 8
    }],
    subtitles: "",
    audioMix: { musicGain: 18 },
    musicAsset: {
      id: assetId,
      name: "ambiance.mp3",
      mimeType: "audio/mpeg",
      size: 12345,
      storagePath: workspaceId + "/" + projectId + "/" + assetId + "-ambiance.mp3"
    }
  };
}

(async () => {
  let dispatchBody = null;
  let storageCalls = 0;
  let uploadGrantCalls = 0;
  let dispatchCalls = 0;
  let activeRuns = [];
  let membership = [{ workspace_id: workspaceId, role: "editor" }];
  global.fetch = async (url, options = {}) => {
    const target = String(url);
    if (target.endsWith("/auth/v1/user")) return response(200, { id: userId });
    if (target.includes("/rest/v1/workspace_members")) return response(200, membership);
    if (target.includes("/rest/v1/projects")) return response(200, [{ id: projectId }]);
    if (target.includes("/rest/v1/assets?select=")) return response(200, []);
    if (target.includes("/rest/v1/assets?on_conflict=id")) {
      assert.equal(options.method, "POST");
      const asset = JSON.parse(options.body);
      assert.equal(asset.id, dispatchBody.inputs.clipo_job_id);
      assert.equal(asset.storage_bucket, "artifacts");
      return response(201, [{ id: asset.id, name: asset.name, storage_bucket: asset.storage_bucket, storage_path: asset.storage_path, mime_type: asset.mime_type, size_bytes: asset.size_bytes }]);
    }
    if (target.includes("/storage/v1/object/upload/sign/artifacts/")) {
      uploadGrantCalls++;
      assert.equal(options.method, "POST");
      assert.equal(options.headers.Authorization, "Bearer user-session-token");
      return response(200, { token: "scoped-one-time-upload-token", url: "/object/upload/sign/artifacts/" + workspaceId + "/" + projectId + "/job/clipo-video.mp4" });
    }
    if (target.includes("/storage/v1/object/sign/media/")) {
      storageCalls++;
      assert.equal(options.method, "POST");
      assert.equal(options.headers.Authorization, "Bearer user-session-token");
      assert.deepEqual(JSON.parse(options.body), { expiresIn: 7200 });
      return response(200, { signedURL: "/object/sign/media/" + workspaceId + "/track.mp3?token=temporary-secret" });
    }
    if (target.includes("/actions/runs?branch=")) return response(200, { workflow_runs: activeRuns });
    if (target.includes("/actions/workflows/clipo-studio-export-render.yml/dispatches")) {
      dispatchCalls++;
      dispatchBody = JSON.parse(options.body);
      assert.equal(options.headers.Authorization, "Bearer server-only-github-token");
      return response(204, null);
    }
    throw new Error("Unexpected fetch target: " + target);
  };

  const req = {
    method: "POST",
    headers: {
      host: "clipo.example",
      origin: "https://clipo.example",
      authorization: "Bearer user-session-token"
    },
    body: { workspaceId, projectId, brief: makeBrief() }
  };
  const res = makeRes();
  await handler(req, res);
  assert.equal(res.code, 202, JSON.stringify(res.body));
  assert.equal(res.body.accepted, true);
  assert.ok(!JSON.stringify(res.body).includes("temporary-secret"));
  assert.equal(storageCalls, 1);
  assert.equal(uploadGrantCalls, 1);
  assert.equal(dispatchBody.ref, "clipo-saas-shell");
  assert.ok(dispatchBody.inputs.clipo_job_id);
  assert.equal(dispatchBody.inputs.storage_base_url, "https://project.supabase.co");
  assert.equal(dispatchBody.inputs.storage_token, "scoped-one-time-upload-token");
  assert.ok(dispatchBody.inputs.storage_path.includes("/" + dispatchBody.inputs.clipo_job_id + "/clipo-video.mp4"));
  const dispatchedBrief = JSON.parse(dispatchBody.inputs.brief_json);
  assert.equal(dispatchedBrief.musicAsset.signedUrl, "https://project.supabase.co/storage/v1/object/sign/media/" + workspaceId + "/track.mp3?token=temporary-secret");

  const successfulDispatchCount = dispatchCalls;
  activeRuns = [1, 2].map((n) => ({
    status: "in_progress",
    display_title: "Clipo Studio short " + workspaceId + " 55555555-5555-4555-8555-555555555555"
  }));
  const limitedRes = makeRes();
  await handler(req, limitedRes);
  assert.equal(limitedRes.code, 429);
  assert.equal(limitedRes.headers["Retry-After"], "45");
  assert.equal(dispatchCalls, successfulDispatchCount);

  activeRuns = [];
  const badBrief = makeBrief();
  badBrief.musicAsset.storagePath = "99999999-9999-4999-8999-999999999999/" + projectId + "/" + assetId + "-ambiance.mp3";
  const badRes = makeRes();
  await handler({ ...req, body: { workspaceId, projectId, brief: badBrief } }, badRes);
  assert.equal(badRes.code, 400);
  assert.equal(storageCalls, 1);

  membership = [];
  const deniedRes = makeRes();
  await handler(req, deniedRes);
  assert.equal(deniedRes.code, 403);
  assert.equal(storageCalls, 1);

  console.log("CLIPO_RENDER_API_RUNTIME_OK: auth, workspace/project authorization, signed audio transfer, fixed workflow dispatch, path rejection");
})().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
