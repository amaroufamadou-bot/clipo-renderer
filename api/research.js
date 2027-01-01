const crypto = require("crypto");

const ALLOWED_HOSTS = new Set([
  "insee.fr", "www.insee.fr",
  "data.gouv.fr", "www.data.gouv.fr",
  "banque-france.fr", "www.banque-france.fr",
  "amf-france.org", "www.amf-france.org",
  "economie.gouv.fr", "www.economie.gouv.fr",
  "service-public.fr", "www.service-public.fr",
  "legifrance.gouv.fr", "www.legifrance.gouv.fr",
  "ec.europa.eu", "data.europa.eu",
  "ecb.europa.eu", "www.ecb.europa.eu",
  "esma.europa.eu", "www.esma.europa.eu",
  "oecd.org", "www.oecd.org",
  "worldbank.org", "www.worldbank.org",
  "imf.org", "www.imf.org",
  "sec.gov", "www.sec.gov",
  "investor.gov", "www.investor.gov",
  "gov.uk", "www.gov.uk",
  "ons.gov.uk", "www.ons.gov.uk",
  "bls.gov", "www.bls.gov",
  "bea.gov", "www.bea.gov",
  "census.gov", "www.census.gov",
  "federalreserve.gov", "www.federalreserve.gov"
]);
const MAX_BYTES = 2 * 1024 * 1024;
const MAX_EXCERPT = 1800;

function send(res, status, data) {
  res.statusCode = status;
  res.setHeader("Content-Type", "application/json; charset=utf-8");
  res.setHeader("Cache-Control", "no-store, max-age=0");
  return res.end(JSON.stringify(data));
}
function validateUrl(value) {
  let parsed;
  try { parsed = new URL(value); } catch { throw new Error("URL invalide."); }
  if (parsed.protocol !== "https:" || !ALLOWED_HOSTS.has(parsed.hostname.toLowerCase()) ||
      parsed.username || parsed.password || (parsed.port && parsed.port !== "443")) {
    throw new Error("Source refusée : utilise une page HTTPS d'un domaine institutionnel autorisé (INSEE, Banque de France, AMF, service-public, UE, OCDE, etc.).");
  }
  parsed.hash = "";
  return parsed;
}
function decodeEntities(value) {
  return value
    .replace(/&nbsp;|&#160;/gi, " ")
    .replace(/&amp;/gi, "&")
    .replace(/&quot;/gi, '"')
    .replace(/&#39;|&apos;/gi, "'")
    .replace(/&lt;/gi, "<")
    .replace(/&gt;/gi, ">")
    .replace(/&#(\d+);/g, (_, n) => String.fromCodePoint(Number(n)))
    .replace(/&#x([\da-f]+);/gi, (_, n) => String.fromCodePoint(parseInt(n, 16)));
}
function meta(html, key) {
  const tags = html.match(/<meta\b[^>]*>/gi) || [];
  for (const tag of tags) {
    const attrs = {};
    const pattern = /([a-zA-Z_:][-a-zA-Z0-9_:.]*)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))/g;
    let match;
    while ((match = pattern.exec(tag))) attrs[match[1].toLowerCase()] = match[2] ?? match[3] ?? match[4] ?? "";
    if ((attrs.property || attrs.name || "").toLowerCase() === key.toLowerCase() && attrs.content) {
      return decodeEntities(attrs.content.trim());
    }
  }
  return "";
}
function extract(html, url) {
  const titleMatch = html.match(/<title[^>]*>([\s\S]*?)<\/title>/i);
  const title = decodeEntities((meta(html, "og:title") || (titleMatch ? titleMatch[1] : "")).replace(/<[^>]*>/g, " ").replace(/\s+/g, " ").trim()).slice(0, 240);
  const publisher = (meta(html, "og:site_name") || meta(html, "application-name") || new URL(url).hostname).slice(0, 120);
  const description = meta(html, "description") || meta(html, "og:description");
  const readable = decodeEntities(html
    .replace(/<!--[\s\S]*?-->/g, " ")
    .replace(/<(script|style|noscript|svg|nav|footer|header|form)[^>]*>[\s\S]*?<\/\1>/gi, " ")
    .replace(/<[^>]+>/g, " ")
    .replace(/\s+/g, " ")).trim();
  const excerpt = (description && description.length >= 120 ? description : readable).slice(0, MAX_EXCERPT);
  if (excerpt.length < 120) throw new Error("La page ne contient pas assez de texte exploitable.");
  return { title: title || publisher, publisher, excerpt, url, sha256: crypto.createHash("sha256").update(html).digest("hex"), retrievedAt: new Date().toISOString(), status: "SOURCE_RETRIEVED_NOT_FACT_CHECKED" };
}
async function supabaseJson(url, key, accessToken) {
  const response = await fetch(url, {
    headers: { apikey: key, Authorization: "Bearer " + accessToken, Accept: "application/json" }
  });
  const body = await response.text();
  let data = null;
  try { data = body ? JSON.parse(body) : null; } catch {}
  return { response, data };
}
async function readLimited(response, maxBytes) {
  if (!response.body || typeof response.body.getReader !== "function") {
    const bytes = await response.arrayBuffer();
    if (bytes.byteLength > maxBytes) throw new Error("La page dépasse la limite de 2 Mo.");
    return new Uint8Array(bytes);
  }
  const reader = response.body.getReader();
  const chunks = [];
  let total = 0;
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    total += value.byteLength;
    if (total > maxBytes) {
      await reader.cancel();
      throw new Error("La page dépasse la limite de 2 Mo.");
    }
    chunks.push(value);
  }
  const bytes = new Uint8Array(total);
  let offset = 0;
  for (const chunk of chunks) { bytes.set(chunk, offset); offset += chunk.byteLength; }
  return bytes;
}
async function retrieve(rawUrl) {
  let url = validateUrl(rawUrl);
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 12000);
  try {
    let response;
    for (let hop = 0; hop <= 3; hop++) {
      response = await fetch(url.toString(), { redirect: "manual", signal: controller.signal, headers: { "Accept": "text/html,application/xhtml+xml;q=0.9", "User-Agent": "ClipoStudioResearch/1.0" } });
      if ([301, 302, 303, 307, 308].includes(response.status)) {
        const location = response.headers.get("location");
        if (!location || hop === 3) throw new Error("Trop de redirections ou redirection invalide.");
        url = validateUrl(new URL(location, url).toString());
        continue;
      }
      break;
    }
    if (!response || !response.ok) throw new Error("La source a répondu avec le statut " + (response ? response.status : "inconnu") + ".");
    const contentType = (response.headers.get("content-type") || "").toLowerCase();
    if (!contentType.includes("text/html") && !contentType.includes("application/xhtml+xml")) throw new Error("Seules les pages HTML sont prises en charge.");
    const declared = Number(response.headers.get("content-length") || 0);
    if (declared > MAX_BYTES) throw new Error("La page dépasse la limite de 2 Mo.");
    const bytes = await readLimited(response, MAX_BYTES);
    const html = new TextDecoder("utf-8").decode(bytes);
    return extract(html, url.toString());
  } finally { clearTimeout(timeout); }
}
module.exports = async function handler(req, res) {
  if (req.method !== "POST") { res.setHeader("Allow", "POST"); return send(res, 405, { error: "Méthode non autorisée." }); }
  const supabaseUrl = process.env.SUPABASE_URL;
  const publishableKey = process.env.SUPABASE_PUBLISHABLE_KEY;
  if (!supabaseUrl || !publishableKey) return send(res, 503, { error: "Le service de recherche Clipo n'est pas configuré." });
  const authorization = req.headers.authorization || "";
  const accessToken = authorization.startsWith("Bearer ") ? authorization.slice(7).trim() : "";
  if (!accessToken || accessToken.length > 8192) return send(res, 401, { error: "Connecte-toi à Clipo pour rechercher des sources." });
  const body = req.body && typeof req.body === "object" ? req.body : {};
  const workspaceId = body.workspaceId;
  if (typeof workspaceId !== "string" || !/^[0-9a-f-]{36}$/i.test(workspaceId)) return send(res, 400, { error: "Espace de travail invalide." });
  const base = supabaseUrl.endsWith("/") ? supabaseUrl.slice(0, -1) : supabaseUrl;
  try {
    const user = await supabaseJson(base + "/auth/v1/user", publishableKey, accessToken);
    if (!user.response.ok || !user.data || !user.data.id) return send(res, 401, { error: "Session Clipo invalide ou expirée." });
    const memberships = await supabaseJson(base + "/rest/v1/workspace_members?select=workspace_id&user_id=eq." +
      encodeURIComponent(user.data.id) + "&workspace_id=eq." + encodeURIComponent(workspaceId), publishableKey, accessToken);
    if (!memberships.response.ok) return send(res, 502, { error: "Impossible de vérifier l'accès à cet espace." });
    if (!Array.isArray(memberships.data) || !memberships.data.length) return send(res, 403, { error: "Tu n'es pas membre de cet espace de travail." });
  } catch (error) {
    return send(res, 502, { error: error.message || "Impossible de vérifier ta session Clipo." });
  }
  const urls = body.urls;
  if (!Array.isArray(urls) || urls.length < 1 || urls.length > 3 || urls.some(x => typeof x !== "string" || x.length > 2048)) {
    return send(res, 400, { error: "Fournis entre 1 et 3 URL valides." });
  }
  const unique = [...new Set(urls.map(x => x.trim()))];
  if (unique.length !== urls.length) return send(res, 400, { error: "Les URL doivent être uniques." });
  const sources = [], errors = [];
  for (const url of unique) {
    try { sources.push(await retrieve(url)); }
    catch (error) { errors.push({ url, error: error.name === "AbortError" ? "Délai de réponse dépassé." : error.message }); }
  }
  if (!sources.length) return send(res, 422, { error: errors.map(x => x.error).join(" "), sources: [], errors });
  return send(res, 200, {
    sources, errors,
    notice: "Les extraits sont des instantanés de pages, pas une vérification des faits. Ouvre les sources originales et valide chaque affirmation avant de générer le script."
  });
};
