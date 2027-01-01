const REPO = "amaroufamadou-bot/clipo-renderer";
const BRANCH = "clipo-saas-shell";
const WORKFLOWS = {
  short: "clipo-studio-export-render.yml",
  long: "clipo-longform-render.yml"
};

function send(res, status, body) {
  return res.status(status).setHeader("Cache-Control", "no-store").json(body);
}
function validUuid(value) {
  return typeof value === "string" && /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(value);
}
async function supabaseJson(url, key, accessToken, options = {}) {
  const response = await fetch(url, {
    ...options,
    headers: {
      apikey: key,
      Authorization: "Bearer " + accessToken,
      Accept: "application/json",
      ...(options.headers || {})
    }
  });
  const body = await response.text();
  let data = null;
  try { data = body ? JSON.parse(body) : null; } catch {}
  return { response, data, body };
}
module.exports = async function handler(req, res) {
  if (req.method !== "GET") {
    res.setHeader("Allow", "GET");
    return send(res, 405, { error: "Méthode non autorisée." });
  }
  const supabaseUrl = process.env.SUPABASE_URL;
  const publishableKey = process.env.SUPABASE_PUBLISHABLE_KEY;
  const githubToken = process.env.CLIPO_GITHUB_TOKEN;
  if (!supabaseUrl || !publishableKey || !githubToken) return send(res, 503, { error: "Le suivi cloud n'est pas configuré côté serveur." });

  const accessToken = (req.headers.authorization || "").replace(/^Bearer\s+/i, "");
  if (!accessToken || accessToken.length > 8192) return send(res, 401, { error: "Session Clipo requise." });
  const query = new URL(req.url || "/", "https://clipo.invalid").searchParams;
  const jobId = query.get("jobId");
  const workspaceId = query.get("workspaceId");
  const projectId = query.get("projectId");
  const format = query.get("format") || "short";
  if (!validUuid(jobId) || !validUuid(workspaceId) || !validUuid(projectId) || !WORKFLOWS[format]) {
    return send(res, 400, { error: "Identifiant de rendu ou format invalide." });
  }

  try {
    const base = supabaseUrl.replace(/\/$/, "");
    const userResult = await supabaseJson(base + "/auth/v1/user", publishableKey, accessToken);
    if (!userResult.response.ok || !userResult.data || !userResult.data.id) return send(res, 401, { error: "Session Clipo invalide ou expirée." });
    const membershipUrl = base + "/rest/v1/workspace_members?select=workspace_id,role&user_id=eq." +
      encodeURIComponent(userResult.data.id) + "&workspace_id=eq." + encodeURIComponent(workspaceId);
    const memberships = await supabaseJson(membershipUrl, publishableKey, accessToken);
    if (!memberships.response.ok) return send(res, 502, { error: "Impossible de vérifier l'accès à cet espace." });
    if (!Array.isArray(memberships.data) || !memberships.data.length) return send(res, 403, { error: "Tu n'es pas membre de cet espace de travail." });
    const projectUrl = base + "/rest/v1/projects?select=id&workspace_id=eq." +
      encodeURIComponent(workspaceId) + "&id=eq." + encodeURIComponent(projectId);
    const projects = await supabaseJson(projectUrl, publishableKey, accessToken);
    if (!projects.response.ok) return send(res, 502, { error: "Impossible de vérifier le projet." });
    if (!Array.isArray(projects.data) || !projects.data.length) return send(res, 404, { error: "Projet introuvable dans cet espace de travail." });

    const workflow = WORKFLOWS[format];
    const expectedTitle = "Clipo Studio " + format + " " + workspaceId + " " + jobId;
    const githubHeaders = {
      Accept: "application/vnd.github+json",
      Authorization: "Bearer " + githubToken,
      "X-GitHub-Api-Version": "2022-11-28"
    };
    const runMatches = candidate => {
      const title = String(candidate.display_title || candidate.name || "");
      return title === expectedTitle || (title.includes(workspaceId) && title.includes(jobId));
    };
    const requestedRunId = query.get("runId");
    let run = null;
    if (requestedRunId) {
      if (!/^[0-9]{1,20}$/.test(requestedRunId)) return send(res, 400, { error: "Identifiant de workflow invalide." });
      const runResponse = await fetch("https://api.github.com/repos/" + REPO + "/actions/runs/" + requestedRunId, { headers: githubHeaders });
      if (runResponse.status === 404) return send(res, 404, { error: "Ce rendu n'existe plus dans l'historique du moteur." });
      if (!runResponse.ok) return send(res, 502, { error: "GitHub ne répond pas au suivi du rendu (" + runResponse.status + ")." });
      run = await runResponse.json();
      if (!runMatches(run)) return send(res, 404, { error: "Ce workflow ne correspond pas à ce rendu Clipo." });
    } else {
      const runsUrl = "https://api.github.com/repos/" + REPO + "/actions/workflows/" +
        encodeURIComponent(workflow) + "/runs?branch=" + encodeURIComponent(BRANCH) + "&event=workflow_dispatch&per_page=100";
      const runsResponse = await fetch(runsUrl, { headers: githubHeaders });
      if (!runsResponse.ok) return send(res, 502, { error: "GitHub ne répond pas au suivi du rendu (" + runsResponse.status + ")." });
      const runsData = await runsResponse.json();
      run = (runsData.workflow_runs || []).find(runMatches);
    }
    if (!run) return send(res, 200, {
      jobId, format, status: "queued", message: "Rendu transmis. Le runner attend son démarrage.",
      retryAfterSeconds: 8
    });

    const workflowUrl = run.html_url || ("https://github.com/" + REPO + "/actions/workflows/" + workflow);
    if (run.status !== "completed") return send(res, 200, {
      jobId, runId: run.id, format, status: run.status === "in_progress" ? "rendering" : "queued",
      message: run.status === "in_progress" ? "Le MP4 est en cours de génération et de contrôle." : "Le rendu est dans la file d'attente.",
      workflowUrl, startedAt: run.run_started_at || run.created_at, retryAfterSeconds: 8
    });
    if (run.conclusion !== "success") return send(res, 200, {
      jobId, runId: run.id, format, status: "failed", conclusion: run.conclusion || "unknown",
      message: "Le rendu a échoué. Consulte le diagnostic du workflow pour connaître l'étape en cause.",
      workflowUrl, completedAt: run.updated_at
    });

    const artifactPath = workspaceId + "/" + projectId + "/" + jobId + "/clipo-video.mp4";
    const encodedPath = artifactPath.split("/").map(encodeURIComponent).join("/");
    const objectUrl = base + "/storage/v1/object/authenticated/artifacts/" + encodedPath;
    const objectCheck = await fetch(objectUrl, {
      method: "HEAD",
      headers: { apikey: publishableKey, Authorization: "Bearer " + accessToken }
    });
    if (!objectCheck.ok) return send(res, 200, {
      jobId, runId: run.id, format, status: "artifact_missing",
      message: "Le rendu a terminé, mais le MP4 privé n'a pas encore été confirmé dans la bibliothèque.",
      workflowUrl, completedAt: run.updated_at, retryAfterSeconds: 8
    });

    const assetName = "clipo-" + format + "-" + jobId.slice(0, 8) + ".mp4";
    const assetLookup = await supabaseJson(base + "/rest/v1/assets?select=id,name,storage_bucket,storage_path,mime_type,size_bytes&workspace_id=eq." +
      encodeURIComponent(workspaceId) + "&id=eq." + encodeURIComponent(jobId), publishableKey, accessToken);
    if (!assetLookup.response.ok) return send(res, 502, { error: "Impossible de vérifier l'inscription du MP4 dans la bibliothèque." });
    let assetRow = Array.isArray(assetLookup.data) ? assetLookup.data[0] : null;
    const canRegisterAsset = ["owner", "admin", "editor"].includes((memberships.data[0] || {}).role);
    if (!assetRow && canRegisterAsset) {
      const assetResult = await supabaseJson(base + "/rest/v1/assets?on_conflict=id", publishableKey, accessToken, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Prefer: "resolution=merge-duplicates,return=representation"
        },
        body: JSON.stringify({
          id: jobId,
          workspace_id: workspaceId,
          project_id: projectId,
          name: assetName,
          storage_bucket: "artifacts",
          storage_path: artifactPath,
          mime_type: "video/mp4",
          size_bytes: Number(objectCheck.headers.get("content-length") || 0) || 0,
          kind: "video",
          metadata: { source: "clipo-render", render_job_id: jobId, render_format: format, qa_status: "verified", workflow_url: workflowUrl },
          created_by: userResult.data.id
        })
      });
      if (!assetResult.response.ok) return send(res, 502, { error: "Le MP4 est stocké, mais son inscription dans la bibliothèque a échoué (" + assetResult.response.status + ")." });
      assetRow = Array.isArray(assetResult.data) ? assetResult.data[0] : null;
    }

    const signedResponse = await supabaseJson(base + "/storage/v1/object/sign/artifacts/" + encodedPath,
      publishableKey, accessToken, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ expiresIn: 3600 }) });
    if (!signedResponse.response.ok) return send(res, 502, { error: "Le MP4 existe, mais son lien privé de téléchargement n'a pas pu être créé." });
    const signedPath = signedResponse.data && (signedResponse.data.signedURL || signedResponse.data.signedUrl);
    if (typeof signedPath !== "string") return send(res, 502, { error: "Supabase n'a pas retourné de lien de téléchargement." });
    let normalizedSignedPath = signedPath;
    if (signedPath.startsWith("/object/sign/artifacts/")) normalizedSignedPath = "/storage/v1" + signedPath;
    const downloadUrl = new URL(normalizedSignedPath, base);
    if (downloadUrl.origin !== new URL(base).origin || !downloadUrl.pathname.includes("/storage/v1/object/sign/artifacts/")) {
      return send(res, 502, { error: "Le lien privé du MP4 est invalide." });
    }
    downloadUrl.searchParams.set("download", "clipo-" + format + ".mp4");
    return send(res, 200, {
      jobId, runId: run.id, format, status: "ready",
      message: assetRow ? "MP4 vérifié et ajouté à la bibliothèque privée." : "MP4 vérifié et téléchargeable. Un éditeur doit encore l'ajouter à la bibliothèque.",
      workflowUrl, downloadUrl: downloadUrl.toString(),
      sizeBytes: Number(objectCheck.headers.get("content-length") || 0) || null,
      asset: assetRow ? { id: assetRow.id, name: assetRow.name, storageBucket: assetRow.storage_bucket, storagePath: assetRow.storage_path, mimeType: assetRow.mime_type } : null,
      assetRegistered: Boolean(assetRow), completedAt: run.updated_at, expiresInSeconds: 3600
    });
  } catch (error) {
    return send(res, 502, { error: error.message || "Impossible de suivre le rendu." });
  }
};
