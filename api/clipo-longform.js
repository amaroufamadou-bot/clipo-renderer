const crypto = require("crypto");
const REPO = "amaroufamadou-bot/clipo-renderer";
const WORKFLOW = "clipo-longform-render.yml";
const BRANCH = "clipo-saas-shell";
const MAX_SCRIPT_BYTES = 60000;

function send(res, status, body) {
  return res.status(status).setHeader("Cache-Control", "no-store").json(body);
}
async function checkRenderCapacity(workspaceId, githubToken) {
  const url = "https://api.github.com/repos/" + REPO + "/actions/runs?branch=" +
    encodeURIComponent(BRANCH) + "&per_page=100";
  const response = await fetch(url, {
    headers: {
      Accept: "application/vnd.github+json",
      Authorization: "Bearer " + githubToken,
      "X-GitHub-Api-Version": "2022-11-28"
    }
  });
  if (!response.ok) throw new Error("Impossible de vérifier la capacité du moteur de rendu (" + response.status + ").");
  const data = await response.json();
  const pattern = /^Clipo Studio (?:short|long) [0-9a-f-]{36} [0-9a-f-]{36}$/i;
  const active = (data.workflow_runs || []).filter(run =>
    ["queued", "in_progress"].includes(run.status) &&
    pattern.test(run.display_title || run.name || "")
  );
  const workspaceActive = active.filter(run =>
    (run.display_title || run.name || "").includes(" " + workspaceId + " ")
  ).length;
  return { globalActive: active.length, workspaceActive };
}
function wordCount(value) {
  const plain = String(value || "").replace(/^\s{0,3}#{1,2}\s+.*$/gm, " ");
  return (plain.match(/[\p{L}\p{N}]+(?:['’-][\p{L}\p{N}]+)*/gu) || []).length;
}
async function supabaseRequest(url, key, accessToken) {
  const response = await fetch(url, { headers: { apikey: key, Authorization: "Bearer " + accessToken, Accept: "application/json" } });
  if (!response.ok) throw new Error("Supabase authorization failed (" + response.status + ").");
  return response.json();
}
module.exports = async function handler(req, res) {
  if (req.method !== "POST") {
    res.setHeader("Allow", "POST");
    return send(res, 405, { error: "Méthode non autorisée." });
  }
  const allowedOrigin = process.env.CLIPO_APP_ORIGIN || (req.headers.host ? "https://" + req.headers.host : "");
  const origin = req.headers.origin || "";
  if (origin && (!allowedOrigin || origin !== allowedOrigin)) return send(res, 403, { error: "Origine non autorisée." });
  if (allowedOrigin) res.setHeader("Access-Control-Allow-Origin", allowedOrigin);
  res.setHeader("Vary", "Origin");

  const supabaseUrl = process.env.SUPABASE_URL;
  const publishableKey = process.env.SUPABASE_PUBLISHABLE_KEY;
  const githubToken = process.env.CLIPO_GITHUB_TOKEN;
  if (!supabaseUrl || !publishableKey || !githubToken) return send(res, 503, { error: "Configuration de rendu long format incomplète côté serveur." });

  const accessToken = (req.headers.authorization || "").replace(/^Bearer\s+/i, "");
  if (!accessToken || accessToken.length > 8192) return send(res, 401, { error: "Session Supabase requise." });
  const body = req.body && typeof req.body === "object" ? req.body : {};
  const { workspaceId, projectId, title, script } = body;
  const voiceDirection = body.voiceDirection || "documentary";
  const visualStyle = body.visualStyle || "editorial";
  const brandName = typeof body.brandName === "string" ? body.brandName.trim() : "CLIPO";
  if (!brandName || brandName.length > 48 || [...brandName].some(ch => ch.charCodeAt(0) < 32)) return send(res, 400, { error: "Le nom de marque doit contenir 1 à 48 caractères sur une seule ligne." });
  if (!["documentary", "pedagogical", "dynamic", "neutral"].includes(voiceDirection)) return send(res, 400, { error: "Style de narration non autorisé." });
  if (!["editorial", "illustration", "archive", "storytelling", "minimal"].includes(visualStyle)) return send(res, 400, { error: "Direction visuelle non autorisée." });
  if (typeof workspaceId !== "string" || !/^[0-9a-f-]{36}$/i.test(workspaceId) ||
      typeof projectId !== "string" || !/^[0-9a-f-]{36}$/i.test(projectId)) {
    return send(res, 400, { error: "Espace de travail ou projet invalide." });
  }
  if (typeof title !== "string" || !title.trim() || title.length > 100) return send(res, 400, { error: "Titre requis (100 caractères maximum)." });
  if (typeof script !== "string" || !script.trim()) return send(res, 400, { error: "Le script long format est requis." });
  const bytes = Buffer.byteLength(script, "utf8");
  if (bytes > MAX_SCRIPT_BYTES) return send(res, 413, { error: "Script trop volumineux (60 Ko maximum)." });
  const words = wordCount(script);
  if (words < 450 || words > 1500) return send(res, 400, { error: "Le script doit contenir 450 à 1 500 mots pour un rendu de 3 à 10 minutes." });

  try {
    const base = supabaseUrl.replace(/\/$/, "");
    const users = await supabaseRequest(base + "/auth/v1/user", publishableKey, accessToken);
    if (!users || !users.id) return send(res, 401, { error: "Session Supabase invalide." });
    const membershipUrl = base + "/rest/v1/workspace_members?select=workspace_id,role&user_id=eq." + encodeURIComponent(users.id) + "&workspace_id=eq." + encodeURIComponent(workspaceId);
    const memberships = await supabaseRequest(membershipUrl, publishableKey, accessToken);
    if (!Array.isArray(memberships) || !memberships.length) return send(res, 403, { error: "Tu n'es pas membre de cet espace de travail." });
    if (!["owner", "admin", "editor"].includes(memberships[0].role)) return send(res, 403, { error: "Le lancement des rendus est réservé aux rôles propriétaire, administrateur et éditeur de cet espace." });
    const projectUrl = base + "/rest/v1/projects?select=id&workspace_id=eq." + encodeURIComponent(workspaceId) + "&id=eq." + encodeURIComponent(projectId);
    const projects = await supabaseRequest(projectUrl, publishableKey, accessToken);
    if (!Array.isArray(projects) || !projects.length) return send(res, 404, { error: "Projet introuvable dans cet espace de travail." });

    const capacity = await checkRenderCapacity(workspaceId, githubToken);
    if (capacity.workspaceActive >= 2 || capacity.globalActive >= 12) {
      res.setHeader("Retry-After", "45");
      return send(res, 429, { error: capacity.workspaceActive >= 2
        ? "Cet espace a déjà deux rendus en cours. Attends qu'un MP4 soit terminé avant d'en lancer un autre."
        : "Le moteur Clipo est très sollicité. Ta demande n'a pas été perdue : réessaie dans 45 secondes.",
        activeInWorkspace: capacity.workspaceActive, activeGlobally: capacity.globalActive, retryAfterSeconds: 45 });
    }

    const jobId = crypto.randomUUID();
    const artifactPath = workspaceId + "/" + projectId + "/" + jobId + "/clipo-video.mp4";
    const uploadGrantResponse = await fetch(base + "/storage/v1/object/upload/sign/artifacts/" + artifactPath.split("/").map(encodeURIComponent).join("/"), {
      method: "POST",
      headers: { apikey: publishableKey, Authorization: "Bearer " + accessToken, "Content-Type": "application/json" },
      body: JSON.stringify({ upsert: false })
    });
    if (!uploadGrantResponse.ok) {
      const detail = (await uploadGrantResponse.text()).slice(0, 300);
      return send(res, 403, { error: "Impossible de préparer le stockage privé du MP4 long format. Vérifie les droits d'ajout sur le bucket artifacts. " + detail });
    }
    const uploadGrant = await uploadGrantResponse.json();
    if (typeof uploadGrant.token !== "string" || !uploadGrant.token) return send(res, 502, { error: "Supabase n'a pas fourni de jeton d'envoi privé pour le MP4 long format." });

    const dispatch = await fetch("https://api.github.com/repos/" + REPO + "/actions/workflows/" + WORKFLOW + "/dispatches", {
      method: "POST",
      headers: { Accept: "application/vnd.github+json", Authorization: "Bearer " + githubToken, "X-GitHub-Api-Version": "2022-11-28", "Content-Type": "application/json" },
      body: JSON.stringify({ ref: BRANCH, inputs: {
        title: title.trim(), script_text: script, script_path: "",
        voice_direction: voiceDirection, visual_style: visualStyle, brand_name: brandName,
        clipo_job_id: jobId, workspace_id: workspaceId, storage_base_url: base,
        storage_path: artifactPath, storage_token: uploadGrant.token
      } })
    });
    if (dispatch.status !== 204) {
      const detail = (await dispatch.text()).slice(0, 400);
      return send(res, 502, { error: "GitHub n'a pas accepté le rendu long format (" + dispatch.status + "). " + detail });
    }
    return send(res, 202, { accepted: true, jobId, status: "queued", wordCount: words, message: "Rendu long format lancé. Clipo suivra le workflow et enregistrera le MP4 16:9 vérifié dans ta bibliothèque privée.", workflowUrl: "https://github.com/" + REPO + "/actions/workflows/" + WORKFLOW });
  } catch (error) {
    return send(res, 502, { error: error.message || "Impossible de lancer le rendu long format." });
  }
};
