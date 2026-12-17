const REPO = "amaroufamadou-bot/clipo-renderer";
module.exports = async function handler(req, res) {
  res.setHeader("Cache-Control", "s-maxage=60, stale-while-revalidate=300");
  try {
    const response = await fetch(`https://api.github.com/repos/${REPO}/releases?per_page=50`, {
      headers: { "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28" }
    });
    if (!response.ok) throw new Error(`GitHub API returned ${response.status}`);
    const releases = await response.json();
    const videos = releases.filter(r => (r.tag_name || "").startsWith("sports-")).flatMap(release => {
      const assets = release.assets || [];
      return assets.filter(a => a.name.endsWith(".mp4")).map(asset => {
        const base = asset.name.replace(/\.mp4$/i, "");
        const metaAsset = assets.find(a => a.name === base + ".json");
        const posterAsset = assets.find(a => a.name === base + ".jpg" || a.name === base + ".png");
        return {
          title: release.name || base,
          video: asset.browser_download_url,
          poster: posterAsset ? posterAsset.browser_download_url : null,
          metadata: metaAsset ? metaAsset.browser_download_url : null,
          sport: "Sport",
          duration: null,
          created: (release.published_at || release.created_at || "").slice(0, 10),
          size: asset.size
        };
      });
    }).sort((a,b) => (b.created || "").localeCompare(a.created || ""));
    res.status(200).json({ videos, count: videos.length, source: "GitHub Releases" });
  } catch (error) {
    res.status(502).json({ error: "Impossible de charger la bibliothèque vidéo.", detail: error.message });
  }
};