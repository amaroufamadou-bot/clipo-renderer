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
        script = r"""
const assert = require('node:assert/strict');
const handler = require('./api/research.js');
const html = '<html><head><title>Statistiques INSEE</title><meta property="og:site_name" content="INSEE"><meta name="description" content="Publication statistique officielle et données détaillées."></head><body><main>' + 'Données publiques et méthodologie. '.repeat(30) + '<script>secret()</script></main></body></html>';
global.fetch = async (url, options) => {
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
  const good = response();
  await handler({method:'POST', body:{urls:['https://www.insee.fr/fr/statistiques/test']}}, good);
  assert.equal(good.statusCode, 200);
  assert.equal(good.body.sources.length, 1);
  assert.equal(good.body.sources[0].title, 'Statistiques INSEE');
  assert.equal(good.body.sources[0].publisher, 'INSEE');
  assert.equal(good.body.sources[0].status, 'SOURCE_RETRIEVED_NOT_FACT_CHECKED');
  assert.ok(!good.body.sources[0].excerpt.includes('secret()'));
  const blocked = response();
  await handler({method:'POST', body:{urls:['https://127.0.0.1/private']}}, blocked);
  assert.equal(blocked.statusCode, 422);
  const wrongMethod = response();
  await handler({method:'GET'}, wrongMethod);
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
            'fetch("/api/research"', 'SOURCE_RETRIEVED_NOT_FACT_CHECKED',
            "parseReviewedClaims", "scriptDraft",
            'constraints_text:JSON.stringify',
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, html)


if __name__ == "__main__":
    unittest.main()
