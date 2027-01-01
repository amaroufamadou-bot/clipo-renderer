const REPO = "amaroufamadou-bot/clipo-renderer";
const WORKFLOWS = {
  short: "clipo-studio-export-render.yml",
  long: "clipo-longform-render.yml"
};

module.exports = async function handler(req, res) {
  res.setHeader("Cache-Control", "no-store");
  res.setHeader("X-Content-Type-Options", "nosniff");
  if (req.method !== "GET") {
    res.setHeader("Allow", "GET");
    return res.status(405).json({ error: "Méthode non autorisée." });
  }

  const rawBase = process.env.SUPABASE_URL || "";
  const base = rawBase.endsWith("/") ? rawBase.slice(0, -1) : rawBase;
  const key = process.env.SUPABASE_PUBLISHABLE_KEY || "";
  const githubToken = process.env.CLIPO_GITHUB_TOKEN || "";
  const issues = [];
  let cloudReady = false;
  let shortReady = false;
  let longReady = false;

  if (!base || !key) {
    issues.push("Configuration Supabase absente.");
  } else {
    try {
      const response = await fetch(base + "/auth/v1/settings", {
        headers: { apikey: key, Accept: "application/json" }
      });
      cloudReady = response.ok;
      if (!cloudReady) issues.push("Le service Auth/Cloud ne répond pas correctement.");
    } catch {
      issues.push("Le service Auth/Cloud est inaccessible.");
    }
  }

  if (!githubToken) {
    issues.push("CLIPO_GITHUB_TOKEN absent des variables serveur.");
  } else {
    for (const [format, workflow] of Object.entries(WORKFLOWS)) {
      try {
        const response = await fetch("https://api.github.com/repos/" + REPO + "/actions/workflows/" + workflow, {
          headers: {
            Accept: "application/vnd.github+json",
            Authorization: "Bearer " + githubToken,
            "X-GitHub-Api-Version": "2022-11-28"
          }
        });
        const ready = response.ok;
        if (format === "short") shortReady = ready;
        else longReady = ready;
        if (!ready) issues.push("Workflow " + format + " inaccessible (HTTP " + response.status + ").");
      } catch {
        issues.push("Workflow " + format + " inaccessible.");
      }
    }
  }

  const rendererReady = cloudReady && shortReady && longReady;
  return res.status(200).json({
    app: "Clipo Studio",
    release: "alpha",
    cloud: { ready: cloudReady },
    rendering: {
      ready: rendererReady,
      short: cloudReady && shortReady,
      long: cloudReady && longReady,
      provider: "github-actions",
      limits: { globalConcurrent: 12, perWorkspaceConcurrent: 2 }
    },
    issues,
    unavailable: ["billing", "native-publishing", "team-invitations"]
  });
};
