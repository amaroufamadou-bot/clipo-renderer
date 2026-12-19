const REPO = "amaroufamadou-bot/clipo-renderer";
const WORKFLOW = "batch-render.yml";
const ALLOWED_ORIGIN = "https://wealth-factory-os.vercel.app";

function send(res, status, data) {
  res.statusCode = status;
  res.setHeader("Content-Type", "application/json; charset=utf-8");
  res.end(JSON.stringify(data));
}
function authorized(req) {
  const expected = process.env.CLIPO_ACCESS_KEY || "";
  const supplied = (req.headers.authorization || "").replace(/^Bearer\s+/i, "");
  if (!expected || !supplied || expected.length !== supplied.length) return false;
  let diff = 0;
  for (let i = 0; i < expected.length; i++) diff |= expected.charCodeAt(i) ^ supplied.charCodeAt(i);
  return diff === 0;
}
async function github(path, options = {}) {
  const token = process.env.CLIPO_GITHUB_TOKEN;
  if (!token) throw new Error("CLIPO_GITHUB_TOKEN manquant dans les variables Vercel.");
  const response = await fetch("https://api.github.com" + path, {
    ...options,
    headers: {
      "Accept": "application/vnd.github+json",
      "Authorization": "Bearer " + token,
      "X-GitHub-Api-Version": "2022-11-28",
      ...(options.headers || {})
    }
  });
  if (!response.ok) {
    const detail = await response.text();
    throw new Error("GitHub API " + response.status + ": " + detail.slice(0, 500));
  }
  if (response.status === 204) return {};
  return response.json();
}
function validateBatch(items) {
  if (!Array.isArray(items) || items.length < 1 || items.length > 5) {
    return "Le lot doit contenir entre 1 et 5 vidéos.";
  }
  const wordCount = s => (s.match(/[\p{L}\p{N}]+(?:['’-][\p{L}\p{N}]+)*/gu) || []).length;
  for (let i = 0; i < items.length; i++) {
    const x = items[i] || {};
    if (typeof x.title !== "string" || !x.title.trim() || x.title.length > 100) return "Vidéo " + (i + 1) + " : titre requis (100 caractères max).";
    if (typeof x.hook !== "string" || !x.hook.trim() || x.hook.length > 250) return "Vidéo " + (i + 1) + " : accroche invalide.";
    const format = typeof x.format === "string" ? x.format : "short";
    const words = wordCount(x.hook + " " + x.script + " " + (x.cta || ""));
    if (!["short", "long-form"].includes(format)) return "Vidéo " + (i + 1) + " : format non autorisé.";
    if (typeof x.script !== "string" || (format === "long-form" ? x.script.length > 12000 || words < 600 || words > 1500 : x.script.length > 7000 || words < 110)) return format === "long-form" ? "Vidéo " + (i + 1) + " : une vidéo longue doit contenir environ 600 à 1 500 mots (12 000 caractères max)." : "Vidéo " + (i + 1) + " : script trop court ou trop long (110 mots minimum, 7 000 caractères max).";
    if (format === "long-form" && x.character_style !== undefined && x.character_style !== "storybook") return "Vidéo " + (i + 1) + " : le format long utilise le personnage Pip.";
    if (x.cta !== undefined && (typeof x.cta !== "string" || x.cta.length > 250)) return "Vidéo " + (i + 1) + " : CTA invalide.";
    if (x.style !== undefined && !["explainer-2d", "navy-gold", "editorial", "terminal"].includes(x.style)) return "Vidéo " + (i + 1) + " : style non autorisé.";
  }
  if (items.some(x => x && x.format === "long-form") && items.length > 1) return "Les vidéos longues doivent être envoyées seules dans leur lot.";
  return null;
}
module.exports = async function handler(req, res) {
  const origin = req.headers.origin || "";
  if (origin && origin !== ALLOWED_ORIGIN) return send(res, 403, { error: "Origine non autorisée." });
  res.setHeader("Access-Control-Allow-Origin", ALLOWED_ORIGIN);
  res.setHeader("Access-Control-Allow-Headers", "Authorization, Content-Type");
  res.setHeader("Access-Control-Allow-Methods", "GET, POST, OPTIONS");
  res.setHeader("Vary", "Origin");
  if (req.method === "OPTIONS") { res.statusCode = 204; return res.end(); }
  if (!["GET", "POST"].includes(req.method)) return send(res, 405, { error: "Méthode non autorisée." });
  if (!authorized(req)) return send(res, 401, { error: "Clé d'accès Clipo invalide ou non configurée." });
  try {
    if (req.method === "POST") {
      const items = req.body && req.body.items;
      const error = validateBatch(items);
      if (error) return send(res, 400, { error });
      const batchJson = JSON.stringify(items);
      if (batchJson.length > 60000) return send(res, 413, { error: "Lot trop volumineux." });
      const activeData = await github("/repos/" + REPO + "/actions/workflows/" + WORKFLOW + "/runs?per_page=20");
      const activeRuns = (activeData.workflow_runs || []).filter(x => ["queued", "in_progress", "waiting", "requested"].includes(x.status));
      if (activeRuns.length >= 2) return send(res, 429, { error: "Capacité maximale atteinte : deux lots sont déjà en cours. Attends qu’un lot se termine avant d’en lancer un autre.", active_runs: activeRuns.length });
      await github("/repos/" + REPO + "/actions/workflows/" + WORKFLOW + "/dispatches", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ref: "main", inputs: { batch_json: batchJson } })
      });
      return send(res, 202, { accepted: true, count: items.length, workflow_url: "https://github.com/" + REPO + "/actions/workflows/" + WORKFLOW });
    }
    const data = await github("/repos/" + REPO + "/actions/workflows/" + WORKFLOW + "/runs?per_page=10");
    return send(res, 200, {
      runs: (data.workflow_runs || []).map(x => ({
        id: x.id, status: x.status, conclusion: x.conclusion,
        created_at: x.created_at, html_url: x.html_url
      }))
    });
  } catch (error) {
    return send(res, 502, { error: error.message || "Erreur de connexion au moteur cloud." });
  }
}
