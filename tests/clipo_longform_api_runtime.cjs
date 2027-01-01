const handler = require("../api/clipo-longform.js");
process.env.SUPABASE_URL = "https://unit-test.supabase.co";
process.env.SUPABASE_PUBLISHABLE_KEY = "sb_publishable_test";
process.env.CLIPO_GITHUB_TOKEN = "ghs_server_only_test";
process.env.CLIPO_APP_ORIGIN = "http://localhost:3000";

const workspaceId = "11111111-1111-4111-8111-111111111111";
const projectId = "22222222-2222-4222-8222-222222222222";
const sentence = Array(30).fill("analyse").join(" ") + ".";
const script = [1, 2, 3].map(n => "## Chapitre " + n + "\n" + Array(5).fill(sentence).join(" ")).join("\n\n");
let dispatchBody = null;
let githubCalls = 0;
let uploadGrantCalls = 0;
global.fetch = async (url, options = {}) => {
  if (String(url).endsWith("/auth/v1/user")) return { ok: true, json: async () => ({ id: "user-123" }) };
  if (String(url).includes("/workspace_members?")) return { ok: true, json: async () => [{ workspace_id: workspaceId, role: "editor" }] };
  if (String(url).includes("/rest/v1/projects?")) return { ok: true, json: async () => [{ id: projectId }] };
  if (String(url).includes("/actions/runs?branch=")) return { ok: true, json: async () => ({ workflow_runs: [] }) };
  if (String(url).includes("/storage/v1/object/upload/sign/artifacts/")) {
    uploadGrantCalls++;
    return { ok: true, json: async () => ({ token: "scoped-longform-upload-token" }), text: async () => "" };
  }
  if (String(url).includes("/actions/workflows/clipo-longform-render.yml/dispatches")) {
    githubCalls++;
    dispatchBody = JSON.parse(options.body);
    return { status: 204, text: async () => "" };
  }
  throw new Error("Unexpected URL: " + url);
};
function response() {
  return {
    code: 0, headers: {}, body: null,
    setHeader(key, value) { this.headers[key] = value; return this; },
    status(code) { this.code = code; return this; },
    json(body) { this.body = body; return this; }
  };
}
(async () => {
  const valid = response();
  await handler({ method: "POST", headers: { host: "localhost:3000", origin: "http://localhost:3000", authorization: "Bearer user-session" },
    body: { workspaceId, projectId, title: "Budget et trésorerie", brandName: "Wealth Factory", script, voiceDirection: "dynamic", visualStyle: "archive" } }, valid);
  if (valid.code !== 202 || valid.body.accepted !== true || valid.body.wordCount !== 450 || !valid.body.jobId) throw new Error("Valid long-form dispatch rejected: " + JSON.stringify(valid));
  if (uploadGrantCalls !== 1 || githubCalls !== 1 || dispatchBody.ref !== "clipo-saas-shell" ||
      dispatchBody.inputs.clipo_job_id !== valid.body.jobId ||
      dispatchBody.inputs.storage_token !== "scoped-longform-upload-token" ||
      !dispatchBody.inputs.storage_path.includes("/" + valid.body.jobId + "/clipo-video.mp4") ||
      dispatchBody.inputs.title !== "Budget et trésorerie" || dispatchBody.inputs.brand_name !== "Wealth Factory" || dispatchBody.inputs.workspace_id !== workspaceId ||
      dispatchBody.inputs.script_text !== script || dispatchBody.inputs.script_path !== "" || dispatchBody.inputs.voice_direction !== "dynamic" || dispatchBody.inputs.visual_style !== "archive") throw new Error("Long-form dispatch payload is incorrect.");
  if (JSON.stringify(dispatchBody).includes("ghs_server_only_test")) throw new Error("GitHub token leaked into dispatch input.");

  const tooShort = response();
  await handler({ method: "POST", headers: { host: "localhost:3000", origin: "http://localhost:3000", authorization: "Bearer user-session" },
    body: { workspaceId, projectId, title: "Short", script: "bonjour ".repeat(449) } }, tooShort);
  if (tooShort.code !== 400 || githubCalls !== 1) throw new Error("Short script must be rejected before dispatch.");

  const invalidStyle = response();
  await handler({ method: "POST", headers: { host: "localhost:3000", origin: "http://localhost:3000", authorization: "Bearer user-session" },
    body: { workspaceId, projectId, title: "Budget", script, visualStyle: "unsafe-style" } }, invalidStyle);
  if (invalidStyle.code !== 400 || githubCalls !== 1) throw new Error("Unsupported visual style must be rejected before dispatch.");

  const wrongOrigin = response();
  await handler({ method: "POST", headers: { host: "localhost:3000", origin: "https://attacker.example", authorization: "Bearer user-session" },
    body: { workspaceId, projectId, title: "Budget", script } }, wrongOrigin);
  if (wrongOrigin.code !== 403 || githubCalls !== 1) throw new Error("Untrusted origin must be rejected.");

  const wrongMethod = response();
  await handler({ method: "GET", headers: {}, body: {} }, wrongMethod);
  if (wrongMethod.code !== 405) throw new Error("Non-POST method must be rejected.");
  process.stdout.write("CLIPO_LONGFORM_API_RUNTIME_OK\n");
})().catch(error => { console.error(error); process.exit(1); });
