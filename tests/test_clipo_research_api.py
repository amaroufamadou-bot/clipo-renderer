import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class ClipoResearchApiTests(unittest.TestCase):
    def test_api_javascript_syntax(self):
        result = subprocess.run(
            ["node", "--check", str(ROOT / "api" / "research.js")],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_source_retrieval_and_rejections(self):
        source = (ROOT / "api" / "research.js").read_text(encoding="utf-8")
        for marker in ("workspace_members", "readLimited(response, MAX_BYTES)", "MAX_BYTES = 2 * 1024 * 1024"):
            with self.subTest(marker=marker):
                self.assertIn(marker, source)
        script = r"""
const assert = require('node:assert/strict');
const handler = require('./api/research.js');
process.env.SUPABASE_URL = 'https://project.lovable.cloud';
process.env.SUPABASE_PUBLISHABLE_KEY = 'sb_publishable_test';
const workspaceId = '11111111-1111-4111-8111-111111111111';
const userId = '22222222-2222-4222-8222-222222222222';
const html = '<html><head><title>Statistiques INSEE</title><meta property="og:site_name" content="INSEE"><meta name="description" content="Publication statistique officielle et données détaillées."></head><body><main>' + 'Données publiques et méthodologie. '.repeat(30) + '<script>secret()</script></main></body></html>';
function apiResponse(status, data) {
  return { ok: status >= 200 && status < 300, status,
    async text() { return typeof data === 'string' ? data : JSON.stringify(data); } };
}
global.fetch = async (url, options = {}) => {
  if (String(url).endsWith('/auth/v1/user')) {
    assert.equal(options.headers.Authorization, 'Bearer session-token');
    return apiResponse(200, { id: userId });
  }
  if (String(url).includes('/rest/v1/workspace_members')) {
    assert.ok(String(url).includes('workspace_id=eq.' + workspaceId));
    return apiResponse(200, [{ workspace_id: workspaceId }]);
  }
  assert.equal(url, 'https://www.insee.fr/fr/statistiques/test');
  assert.equal(options.redirect, 'manual');
  const bytes = new TextEncoder().encode(html);
  return {
    ok: true, status: 200,
    headers: { get(name) { return name.toLowerCase() === 'content-type' ? 'text/html; charset=utf-8' : null; } },
    async arrayBuffer() { return bytes.buffer; }
  };
};
function response() {
  return { headers: {}, setHeader(k,v){this.headers[k]=v;}, end(body){this.body=JSON.parse(body);} };
}
(async () => {
  const request = { method:'POST', headers:{authorization:'Bearer session-token'},
    body:{workspaceId, urls:['https://www.insee.fr/fr/statistiques/test']} };
  const good = response();
  await handler(request, good);
  assert.equal(good.statusCode, 200);
  assert.equal(good.body.sources.length, 1);
  assert.equal(good.body.sources[0].title, 'Statistiques INSEE');
  assert.equal(good.body.sources[0].publisher, 'INSEE');
  assert.equal(good.body.sources[0].status, 'SOURCE_RETRIEVED_NOT_FACT_CHECKED');
  assert.ok(!good.body.sources[0].excerpt.includes('secret()'));

  const noSession = response();
  await handler({method:'POST',headers:{},body:request.body}, noSession);
  assert.equal(noSession.statusCode, 401);

  const noWorkspace = response();
  global.fetch = async url => String(url).endsWith('/auth/v1/user')
    ? apiResponse(200,{id:userId}) : apiResponse(200,[]);
  await handler(request, noWorkspace);
  assert.equal(noWorkspace.statusCode, 403);

  const blocked = response();
  global.fetch = async url => String(url).endsWith('/auth/v1/user')
    ? apiResponse(200,{id:userId}) : String(url).includes('/workspace_members')
      ? apiResponse(200,[{workspace_id:workspaceId}]) : apiResponse(500,{});
  await handler({...request,body:{workspaceId,urls:['https://127.0.0.1/private']}}, blocked);
  assert.equal(blocked.statusCode, 422);

  const wrongMethod = response();
  await handler({method:'GET',headers:{}}, wrongMethod);
  assert.equal(wrongMethod.statusCode, 405);
})().catch(error => { console.error(error); process.exit(1); });
"""
        result = subprocess.run(
            ["node", "-e", script], cwd=ROOT, capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_clipo_ui_exposes_source_grounded_script_flow(self):
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        for marker in (
            'id="researchSources"', 'id="researchResults"',
            'id="reviewedClaims"', 'id="generateScript"',
            'fetch("/api/research"', "parseReviewedClaims", "scriptDraft",
            'constraints_text:JSON.stringify', 'workspaceId:cloudWorkspace.id',
            '"Authorization":"Bearer "+accessToken',
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, html)


if __name__ == "__main__":
    unittest.main()
