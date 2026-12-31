module.exports = function handler(req, res) {
  if (req.method !== "GET") {
    res.setHeader("Allow", "GET");
    return res.status(405).json({ error: "Method not allowed" });
  }

  const url = process.env.SUPABASE_URL;
  const publishableKey = process.env.SUPABASE_PUBLISHABLE_KEY;

  res.setHeader("Cache-Control", "no-store, max-age=0");
  res.setHeader("Content-Type", "application/json; charset=utf-8");

  if (!url || !publishableKey || !/^https:\/\//.test(url) || !publishableKey.startsWith("sb_publishable_")) {
    return res.status(503).json({ error: "Cloud configuration unavailable" });
  }

  // This endpoint intentionally exposes only Supabase's public URL and publishable key.
  // Never add a service-role key, secret key, OAuth secret, or GitHub token here.
  return res.status(200).json({ url, publishableKey });
};
