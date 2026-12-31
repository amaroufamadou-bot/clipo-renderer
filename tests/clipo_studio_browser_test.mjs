import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { setTimeout as delay } from "node:timers/promises";
import { chromium } from "playwright";
import { readFile } from "node:fs/promises";

const base = process.env.CLIPO_E2E_URL || "http://127.0.0.1:8765/index.html";
const server = spawn("python3", ["-m", "http.server", "8765", "--bind", "127.0.0.1"], { stdio: "ignore" });
let browser;
try {
  let ready = false;
  for (let i = 0; i < 40; i++) {
    try { const response = await fetch(base); if (response.ok) { ready = true; break; } } catch {}
    await delay(250);
  }
  assert.ok(ready, "Clipo static server did not start");
  browser = await chromium.launch({ headless: true, args: ["--no-sandbox"] });
  const context = await browser.newContext({ acceptDownloads: true, serviceWorkers: "block" });
  const page = await context.newPage();

  await page.route("https://esm.sh/@supabase/supabase-js@2", route => route.fulfill({
    status: 200, contentType: "application/javascript",
    body: "export function createClient(){return {auth:{getSession:async()=>({data:{session:null},error:null}),onAuthStateChange:()=>({data:{subscription:{unsubscribe(){}}}})}}}"
  }));
  await page.route("**/api/config", route => route.fulfill({
    status: 503, contentType: "application/json", body: JSON.stringify({ error: "Local E2E mode" })
  }));
  await page.route("**/api/research", route => route.fulfill({
    status: 200, contentType: "application/json",
    body: JSON.stringify({ sources: [{
      title: "Publication de démonstration INSEE", publisher: "INSEE",
      url: "https://www.insee.fr/fr/statistiques/e2e",
      excerpt: "Extrait de démonstration destiné à vérifier le flux de recherche, sans donnée statistique réelle. ".repeat(5),
      status: "SOURCE_RETRIEVED_NOT_FACT_CHECKED"
    }], errors: [], notice: "E2E stub" })
  }));

  await page.goto(base, { waitUntil: "domcontentloaded" });
  await page.locator('.nav[data-page="create"]').click();
  await page.locator("#videoTitle").fill("Test de création Clipo");
  await page.locator("#topic").fill("Comprendre un budget personnel avec des sources vérifiées");
  await page.locator("#sources").fill("https://www.insee.fr/fr/statistiques/e2e");
  await page.locator("#researchSources").click();
  await page.waitForFunction(() => document.getElementById("researchStatus").textContent.includes("source(s) récupérée(s)"));
  await page.locator("#reviewedClaims").fill("https://www.insee.fr/fr/statistiques/e2e | Cette phrase est une affirmation de démonstration, pas une statistique.");
  const expectedHooks = {
    question: "Que disent réellement les sources sur",
    contrast: "Entre ce que l'on croit savoir sur",
    scenario: "Avant de prendre une décision sur"
  };
  for (const [style, prefix] of Object.entries(expectedHooks)) {
    await page.locator("#hookStyle").selectOption(style);
    await page.locator("#generateScript").click();
    const draft = await page.locator("#scriptDraft").inputValue();
    assert.ok(draft.includes(prefix), "Hook " + style + " was not generated");
    assert.ok(draft.includes("Cette phrase est une affirmation de démonstration"));
  }
  await page.locator("#briefForm button[type=submit]").click();
  await page.waitForSelector("#page-studio:not(.hidden)");
  await page.waitForSelector('[data-scene="0"]');

  await page.locator('[data-scene="0"]').fill("Narration de scène modifiée pour le test.");
  await page.locator('[data-duration="0"]').fill("9");
  await page.locator('[data-visual="0"]').fill("Plan rapproché sur un carnet de budget, mouvement lent de caméra.");
  await page.locator('[data-transition="0"]').selectOption("fade");
  await page.locator("#saveScenes").click();
  let state = await page.evaluate(() => JSON.parse(localStorage.getItem("clipo.studio.v1")));
  let scene = state.videos[0].scenes[0];
  assert.equal(scene.text, "Narration de scène modifiée pour le test.");
  assert.equal(scene.duration, 9);
  assert.equal(scene.visualPrompt, "Plan rapproché sur un carnet de budget, mouvement lent de caméra.");
  assert.equal(scene.transition, "fade");

  await page.locator("#addScene").click();
  assert.equal(await page.locator("[data-scene]").count(), 5);
  await page.locator('[data-duplicate="0"]').click();
  assert.equal(await page.locator("[data-scene]").count(), 6);
  await page.locator('[data-delete="1"]').click();
  assert.equal(await page.locator("[data-scene]").count(), 5);

  await page.locator('[data-go="library"]').click();
  await page.locator("#mediaInput").setInputFiles({
    name: "clipo-test-music.wav",
    mimeType: "audio/wav",
    buffer: Buffer.from("UklGRiQAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQAAAAA=", "base64")
  });
  await page.waitForFunction(() => {
    const s = JSON.parse(localStorage.getItem("clipo.studio.v1") || "{}");
    return (s.assets || []).some(a => (a.type || "").startsWith("audio/"));
  });
  await page.locator('.nav[data-page="studio"]').click();
  const audioId = await page.evaluate(() => {
    const s = JSON.parse(localStorage.getItem("clipo.studio.v1"));
    return s.assets.find(a => (a.type || "").startsWith("audio/")).id;
  });
  await page.locator("#musicTrack").selectOption(audioId);
  await page.waitForFunction(() => Boolean(document.getElementById("musicPreview").src));
  await page.locator("#musicGain").fill("22");
  await page.locator("#musicGain").dispatchEvent("change");
  state = await page.evaluate(() => JSON.parse(localStorage.getItem("clipo.studio.v1")));
  assert.equal(state.audioMix.musicAssetId, audioId);
  assert.equal(state.audioMix.musicGain, 22);
  assert.equal(await page.locator("#musicPreview").evaluate(el => el.volume), 0.22);

  const srt = "1\n00:00:00,000 --> 00:00:01,000\nBonjour Clipo\n";
  await page.locator("#srtInput").setInputFiles({
    name: "clipo-test.srt", mimeType: "text/plain", buffer: Buffer.from(srt)
  });
  await page.waitForFunction(() => document.getElementById("subtitleStatus").textContent.includes("blocs détectés"));
  const downloadPromise = page.waitForEvent("download");
  await page.locator("#exportSrt").click();
  const download = await downloadPromise;
  const file = await download.path();
  assert.equal(await readFile(file, "utf8"), srt);

  console.log("CLIPO_BROWSER_E2E_OK: source research UI, 3 hook variants, brief save, scene edit/duplicate/delete, music preview/gain persistence, SRT import/export");
} finally {
  if (browser) await browser.close();
  server.kill("SIGTERM");
}
