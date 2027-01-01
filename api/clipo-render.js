const crypto = require("crypto");
const REPO = "amaroufamadou-bot/clipo-renderer";
const WORKFLOW = "clipo-studio-export-render.yml";
const BRANCH = "clipo-saas-shell";
const MAX_BRIEF_BYTES = 60000;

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
  return (String(value || "").match(/[\p{L}\p{N}]+(?:['’-][\p{L}\p{N}]+)*/gu) || []).length;
}
function validateBrief(brief, workspaceId) {
  if (!brief || typeof brief !== "object" || Array.isArray(brief) || brief.clipoExportVersion !== 1) return "Export Clipo Studio version 1 attendu.";
  if (brief.format !== "short") return "Le moteur cloud accepte actuellement les formats Short uniquement.";
  if (typeof brief.title !== "string" || !brief.title.trim() || brief.title.length > 100) return "Titre requis (100 caractères maximum).";
  if (typeof brief.hook !== "string" || !brief.hook.trim() || brief.hook.length > 500) return "Accroche invalide.";
  if (typeof brief.cta !== "string" || !brief.cta.trim() || brief.cta.length > 500) return "Appel à l'action requis.";
  if (!["documentary", "pedagogical", "dynamic", "neutral"].includes(brief.voice)) return "Style de narration non autorisé.";
  const styles = ["Motion design éditorial", "Illustration 2D", "Documentaire / archives", "Storytelling animé", "Minimaliste typographique"];
  if (!styles.includes(brief.visual)) return "Direction visuelle non prise en charge.";
  if (!Array.isArray(brief.scenes) || brief.scenes.length < 1 || brief.scenes.length > 80) return "Le storyboard doit contenir de 1 à 80 scènes.";
  for (const [index, scene] of brief.scenes.entries()) {
    if (!scene || typeof scene.text !== "string" || !scene.text.trim() || scene.text.length > 4000) return "Narration invalide pour la scène " + (index + 1) + ".";
    if (scene.visualPrompt !== undefined && (typeof scene.visualPrompt !== "string" || scene.visualPrompt.length > 1000)) return "Intention visuelle invalide pour la scène " + (index + 1) + ".";
    if (!["cut", "fade", "dissolve", "slide"].includes(scene.transition || "cut")) return "Transition non prise en charge pour la scène " + (index + 1) + ".";
    if (scene.duration !== undefined && scene.duration !== null && (!Number.isFinite(Number(scene.duration)) || Number(scene.duration) < 1 || Number(scene.duration) > 180)) return "Durée invalide pour la scène " + (index + 1) + ".";
  }
  if (wordCount(brief.hook + " " + brief.scenes.map(x => x.text).join(" ") + " " + brief.cta) < 30) return "Le script doit contenir au moins 30 mots.";
  if (brief.musicAsset !== null && brief.musicAsset !== undefined) {
    const asset = brief.musicAsset;
    const allowedAudio = ["audio/mpeg", "audio/mp3", "audio/wav", "audio/x-wav", "audio/mp4", "audio/aac", "audio/ogg", "audio/flac"];
    const safePath = typeof asset.id === "string" && /^[0-9a-f-]{36}$/i.test(asset.id) && typeof asset.storagePath === "string" && new RegExp("^" + workspaceId + "/(?:[0-9a-f-]{36}|shared)/" + asset.id + "-[A-Za-z0-9._-]{1,100}$", "i").test(asset.storagePath);
    if (!safePath || typeof asset.mimeType !== "string" || !allowedAudio.includes(asset.mimeType.toLowerCase())) return "La piste doit être un fichier audio du workspace stocké dans la bibliothèque cloud.";
    if (!Number.isSafeInteger(Number(asset.size)) || Number(asset.size) < 1 || Number(asset.size) > 20 * 1024 * 1024) return "La piste musicale doit peser 20 Mo maximum.";
  }
  const gain = Number(brief.audioMix && brief.audioMix.musicGain !== undefined ? brief.audioMix.musicGain : 12);
  if (!Number.isFinite(gain) || gain < 0 || gain > 35) return "Volume musical hors limites.";
  if (typeof brief.subtitles !== "string" || brief.subtitles.length > 500000) return "Sous-titres invalides.";
  return null;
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
  if (!supabaseUrl || !publishableKey || !githubToken) return send(res, 503, { error: "Configuration de rendu incomplète : SUPABASE_URL, SUPABASE_PUBLISHABLE_KEY et CLIPO_GITHUB_TOKEN sont requis côté serveur." });

  const accessToken = (req.headers.authorization || "").replace(/^Bearer\s+/i, "");
  if (!accessToken || accessToken.length > 8192) return send(res, 401, { error: "Session Supabase requise." });
  const body = req.body && typeof req.body === "object" ? req.body : {};
  const { workspaceId, projectId, brief } = body;
  if (typeof workspaceId !== "string" || !/^[0-9a-f-]{36}$/i.test(workspaceId) || typeof projectId !== "string" || !/^[0-9a-f-]{36}$/i.test(projectId)) {
    return send(res, 400, { error: "Espace de travail ou projet invalide." });
  }
  const validationError = validateBrief(brief, workspaceId);
  if (validationError) return send(res, 400, { error: validationError });
  const briefJson = JSON.stringify(brief);
  if (Buffer.byteLength(briefJson, "utf8") > MAX_BRIEF_BYTES) return send(res, 413, { error: "Brief trop volumineux (60 Ko maximum)." });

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
      return send(res, 403, { error: "Impossible de préparer le stockage privé du MP4. Vérifie les droits d'ajout sur le bucket artifacts. " + detail });
    }
    const uploadGrant = await uploadGrantResponse.json();
    if (typeof uploadGrant.token !== "string" || !uploadGrant.token) return send(res, 502, { error: "Supabase n'a pas fourni de jeton d'envoi privé pour le MP4." });

    if (brief.musicAsset) {
      const storagePath = brief.musicAsset.storagePath.split("/").map(encodeURIComponent).join("/");
      const signedResponse = await fetch(base + "/storage/v1/object/sign/media/" + storagePath, {
        method: "POST",
        headers: { apikey: publishableKey, Authorization: "Bearer " + accessToken, "Content-Type": "application/json" },
        body: JSON.stringify({ expiresIn: 7200 })
      });
      if (!signedResponse.ok) return send(res, 403, { error: "Impossible de créer un lien temporaire pour cette piste audio. Vérifie que le fichier appartient à ton workspace." });
      const signed = await signedResponse.json();
      const rawSignedUrl = signed.signedURL || signed.signedUrl || "";
      const signedUrl = /^https:\/\//i.test(rawSignedUrl)
        ? new URL(rawSignedUrl)
        : new URL(rawSignedUrl.startsWith("/object/sign/") ? "/storage/v1" + rawSignedUrl : rawSignedUrl, base);
      if (signedUrl.origin !== new URL(base).origin || !signedUrl.pathname.includes("/storage/v1/object/sign/media/")) return send(res, 502, { error: "Lien de stockage signé invalide." });
      brief.musicAsset.signedUrl = signedUrl.toString();
    }
    const finalBriefJson = JSON.stringify(brief);
    if (Buffer.byteLength(finalBriefJson, "utf8") > MAX_BRIEF_BYTES) return send(res, 413, { error: "Brief trop volumineux après ajout du média." });

    const dispatch = await fetch("https://api.github.com/repos/" + REPO + "/actions/workflows/" + WORKFLOW + "/dispatches", {
      method: "POST",
      headers: { Accept: "application/vnd.github+json", Authorization: "Bearer " + githubToken, "X-GitHub-Api-Version": "2022-11-28", "Content-Type": "application/json" },
      body: JSON.stringify({ ref: BRANCH, inputs: {
        brief_json: finalBriefJson,
        clipo_job_id: jobId,
        workspace_id: workspaceId,
        storage_base_url: base,
        storage_path: artifactPath,
        storage_token: uploadGrant.token
      } })
    });
    if (dispatch.status !== 204) {
      const detail = (await dispatch.text()).slice(0, 400);
      return send(res, 502, { error: "GitHub n'a pas accepté le rendu (" + dispatch.status + "). " + detail });
    }
    return send(res, 202, { accepted: true, jobId, status: "queued", message: "Rendu lancé. Clipo suivra le workflow et enregistrera le MP4 vérifié dans ta bibliothèque privée.", workflowUrl: "https://github.com/" + REPO + "/actions/workflows/" + WORKFLOW });
  } catch (error) {
    return send(res, 502, { error: error.message || "Impossible de lancer le rendu cloud." });
  }
};
