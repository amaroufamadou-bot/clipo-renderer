module.exports = function handler(req, res) {
  res.setHeader("Cache-Control", "no-store");
  res.setHeader("X-Content-Type-Options", "nosniff");
  if (req.method !== "GET") {
    res.setHeader("Allow", "GET");
    return res.status(405).json({ error: "Méthode non autorisée." });
  }
  const cloudReady = Boolean(process.env.SUPABASE_URL && process.env.SUPABASE_PUBLISHABLE_KEY);
  const rendererReady = Boolean(cloudReady && process.env.CLIPO_GITHUB_TOKEN);
  return res.status(200).json({
    app: "Clipo Studio",
    release: "alpha",
    cloud: { ready: cloudReady },
    rendering: {
      ready: rendererReady,
      short: rendererReady,
      long: rendererReady,
      provider: "github-actions"
    },
    unavailable: ["billing", "native-publishing", "team-invitations"]
  });
};
