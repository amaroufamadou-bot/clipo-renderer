const REPO = "amaroufamadou-bot/clipo-renderer";
const WORKFLOW = "sports-animation.yml";
module.exports = async function handler(req, res) {
  if (req.method !== "POST") return res.status(405).json({ error: "Méthode non autorisée." });
  const token = process.env.SPORTS_GITHUB_TOKEN;
  if (!token) return res.status(503).json({ error: "Le moteur est prêt, mais le déclenchement sécurisé n'est pas encore configuré. Ajoute SPORTS_GITHUB_TOKEN dans les variables d'environnement Vercel du site Sports." });
  let body = req.body;
  if (typeof body === "string") { try { body = JSON.parse(body); } catch { body = null; } }
  if (!body || typeof body !== "object") return res.status(400).json({ error: "Données de projet invalides." });
  const title = String(body.title || "").trim().slice(0, 80);
  const script = String(body.script || "").trim().slice(0, 1800);
  const sports = ["Football","Basketball","Tennis","Boxe","Rugby","Athlétisme","Fitness","Autre"];
  const formats = ["9:16","16:9","1:1"];
  if (!title || !script) return res.status(400).json({ error: "Titre et scénario obligatoires." });
  if (!sports.includes(body.sport) || !formats.includes(body.format)) return res.status(400).json({ error: "Sport ou format invalide." });
  const job = { title, script, sport: body.sport, format: body.format, duration: [15,30,45,60].includes(Number(body.duration)) ? Number(body.duration) : 15, language: body.language === "en" ? "en" : "fr", captions: body.captions !== false, style: "comics" };
  const response = await fetch(`https://api.github.com/repos/${REPO}/actions/workflows/${WORKFLOW}/dispatches`, {
    method: "POST",
    headers: { "Authorization": `Bearer ${token}`, "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28", "Content-Type": "application/json" },
    body: JSON.stringify({ ref: "wealth-factory-sports-animation", inputs: { job_json: JSON.stringify(job) } })
  });
  if (response.status !== 204) {
    const detail = await response.text();
    return res.status(502).json({ error: "GitHub n'a pas accepté le rendu.", detail: detail.slice(0, 400) });
  }
  res.status(202).json({ ok: true, message: "Rendu envoyé à GitHub Actions.", run_url: "https://github.com/" + REPO + "/actions/workflows/" + WORKFLOW });
};