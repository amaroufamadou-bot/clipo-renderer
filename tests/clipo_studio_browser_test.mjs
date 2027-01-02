import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { setTimeout as delay } from "node:timers/promises";
import { chromium } from "playwright";
import { readFile } from "node:fs/promises";
import { request as httpRequest } from "node:http";

const base = process.env.CLIPO_E2E_URL || "http://127.0.0.1:8765/index.html";
function formatSrtTime(ms) { const h=Math.floor(ms/3600000),m=Math.floor(ms%3600000/60000),sec=Math.floor(ms%60000/1000),millis=ms%1000;return `${String(h).padStart(2,"0")}:${String(m).padStart(2,"0")}:${String(sec).padStart(2,"0")},${String(millis).padStart(3,"0")}`; }
function makeWav(seconds = 2, sampleRate = 8000) {
  const frames = seconds * sampleRate;
  const wav = Buffer.alloc(44 + frames * 2);
  wav.write("RIFF", 0); wav.writeUInt32LE(wav.length - 8, 4); wav.write("WAVE", 8);
  wav.write("fmt ", 12); wav.writeUInt32LE(16, 16); wav.writeUInt16LE(1, 20);
  wav.writeUInt16LE(1, 22); wav.writeUInt32LE(sampleRate, 24);
  wav.writeUInt32LE(sampleRate * 2, 28); wav.writeUInt16LE(2, 32); wav.writeUInt16LE(16, 34);
  wav.write("data", 36); wav.writeUInt32LE(frames * 2, 40);
  for (let i = 0; i < frames; i++) wav.writeInt16LE(Math.round(Math.sin(2 * Math.PI * 440 * i / sampleRate) * 5000), 44 + i * 2);
  return wav;
}
const server = spawn("python3", ["-m", "http.server", "8765", "--bind", "127.0.0.1"], { stdio: "ignore" });
let browser;
try {
  let ready = false;
  for (let i = 0; i < 40; i++) {
    try {
      const reachable = await new Promise(resolve => {
        const url = new URL(base);
        const req = httpRequest({ hostname: url.hostname, port: url.port || 80, path: url.pathname, method: "GET" }, response => {
          response.resume();
          resolve(response.statusCode === 200);
        });
        req.setTimeout(1000, () => { req.destroy(); resolve(false); });
        req.on("error", () => resolve(false));
        req.end();
      });
      if (reachable) { ready = true; break; }
    } catch {}
    await delay(250);
  }
  assert.ok(ready, "Clipo static server did not start");
  browser = await chromium.launch({ headless: true, args: ["--no-sandbox"] });
  const context = await browser.newContext({ acceptDownloads: true, serviceWorkers: "block" });
  const page = await context.newPage();
  const dialogMessages = [];
  page.on("dialog", dialog => { dialogMessages.push(dialog.message()); dialog.accept(); });

  await page.route("https://esm.sh/@supabase/supabase-js@2", route => route.fulfill({
    status: 200, contentType: "application/javascript",
    body: "export function createClient(){return {auth:{getSession:async()=>({data:{session:null},error:null}),onAuthStateChange:()=>({data:{subscription:{unsubscribe(){}}}})}}}"
  }));
  await page.route("**/api/config", route => route.fulfill({
    status: 503, contentType: "application/json", body: JSON.stringify({ error: "Local E2E mode" })
  }));
  await page.route("**/api/research", route => {
    const headers = route.request().headers();
    const body = JSON.parse(route.request().postData() || "{}");
    assert.equal(headers.authorization, "Bearer test-session-token");
    assert.equal(body.workspaceId, "11111111-1111-4111-8111-111111111111");
    return route.fulfill({
      status: 200, contentType: "application/json",
      body: JSON.stringify({ sources: [{
        title: "Publication de démonstration INSEE", publisher: "INSEE",
        url: "https://www.insee.fr/fr/statistiques/e2e",
        excerpt: "Extrait de démonstration destiné à vérifier le flux de recherche, sans donnée statistique réelle. ".repeat(5),
        status: "SOURCE_RETRIEVED_NOT_FACT_CHECKED"
      }], errors: [], notice: "E2E stub" })
    });
  });

  await page.goto(base, { waitUntil: "domcontentloaded" });
  await page.locator(".dashboardHero").waitFor({ state: "visible" });
  assert.match(await page.locator(".dashboardHero h1").textContent(), /De l’idée au/);
  assert.equal(await page.locator(".heroAside").isVisible(), true, "Desktop hero visual should be visible");
  const desktopAccent = await page.locator(".dashboardHero h1 span").evaluate(el => getComputedStyle(el).color);
  assert.notEqual(desktopAccent, "rgba(0, 0, 0, 0)", "Hero accent text should have a rendered color");
  await page.locator(".heroActions [data-go=create]").click();
  await page.waitForSelector("#page-create:not(.hidden)");
  await page.locator('.nav[data-page="overview"]').click();
  await page.setViewportSize({ width: 390, height: 844 });
  assert.equal(await page.locator(".heroAside").isVisible(), false, "Decorative hero visual should be hidden on narrow screens");
  assert.equal(await page.locator(".mobileDock").isVisible(), true, "Primary mobile navigation dock should be visible");
  const mobileOverflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  assert.ok(mobileOverflow <= 1, "Mobile layout should not overflow horizontally: " + mobileOverflow + "px");
  await page.locator('.mobileDock [data-go="create"]').click();
  await page.waitForSelector("#page-create:not(.hidden)");
  assert.equal(await page.locator('.mobileDock [data-go="create"]').evaluate(el => el.classList.contains("active")), true);
  await page.locator('.mobileDock [data-go="library"]').click();
  await page.waitForSelector("#page-library:not(.hidden)");
  await page.locator('.mobileDock [data-go="overview"]').click();
  await page.waitForSelector("#page-overview:not(.hidden)");
  await page.setViewportSize({ width: 1280, height: 800 });

  await page.evaluate(() => {
    cloudUser = { id: "22222222-2222-4222-8222-222222222222", email: "e2e@clipo.test" };
    cloudWorkspace = { id: "11111111-1111-4111-8111-111111111111", name: "E2E Studio" };
    cloudClient = { auth: { getSession: async () => ({ data: { session: { access_token: "test-session-token" } }, error: null }) } };
  });
  await page.evaluate(() => {
    const event = new Event("beforeinstallprompt", { cancelable: true });
    event.prompt = async () => {};
    event.userChoice = Promise.resolve({ outcome: "accepted" });
    window.dispatchEvent(event);
  });
  await page.locator("#installAppBtn").click();
  await page.waitForFunction(() => document.getElementById("pwaInstallStatus").textContent.includes("Installation acceptée"));
  assert.equal(await page.locator("#installAppBtn").isVisible(), true);

  await page.locator('.nav[data-page="projects"]').click();
  await page.locator("#projectName").fill("Wealth Factory");
  await page.locator("#projectPosition").fill("Finance et entrepreneuriat");
  await page.locator("#projectPlatform").selectOption("YouTube");
  await page.locator("#projectAudience").fill("Débutants");
  await page.locator("#projectDescription").fill("Ton pédagogique et concret.");
  await page.locator("#projectForm button[type=submit]").click();
  await page.waitForFunction(() => JSON.parse(localStorage.getItem("clipo.studio.v1") || "{}").projects.length === 1);
  let projectState = await page.evaluate(() => JSON.parse(localStorage.getItem("clipo.studio.v1")));
  assert.equal(projectState.projects[0].name, "Wealth Factory");
  assert.equal(projectState.projects[0].position, "Finance et entrepreneuriat");
  assert.equal(projectState.projects[0].platform, "YouTube");
  await page.locator("#projectName").fill("wealth factory");
  await page.locator("#projectForm button[type=submit]").click();
  assert.match(await page.locator("#projectFormStatus").textContent(), /déjà ce nom/i);
  await page.locator("#projectSearch").fill("Débutants");
  assert.equal(await page.locator("#projectRows tr").count(), 1);
  await page.locator("#projectSearch").fill("aucun résultat");
  assert.match(await page.locator("#projectRows").textContent(), /Aucun résultat/i);
  await page.locator("#projectSearch").fill("");
  await page.locator("#projectName").fill("Ranked Arena");
  await page.locator("#projectPosition").fill("Jeu vidéo et compétition");
  await page.locator("#projectPlatform").selectOption("YouTube");
  await page.locator("#projectForm button[type=submit]").click();
  await page.waitForFunction(() => JSON.parse(localStorage.getItem("clipo.studio.v1") || "{}").projects.length === 2);
  await page.locator('.nav[data-page="create"]').click();
  await page.locator("#briefProject").selectOption({ label: "Wealth Factory" });
  await page.locator("#videoTitle").fill("Test de création Clipo");
  await page.locator("#topic").fill("Comprendre un budget personnel avec des sources vérifiées");
  await page.locator("#sources").fill("https://www.insee.fr/fr/statistiques/e2e");
  await page.locator("#researchSources").click();
  await page.waitForFunction(() => document.getElementById("researchStatus").textContent.includes("source(s) récupérée(s)"));
  await page.evaluate(() => { cloudUser = null; cloudWorkspace = null; cloudClient = null; });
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
  let savedBriefState = await page.evaluate(() => JSON.parse(localStorage.getItem("clipo.studio.v1")));
  assert.equal(savedBriefState.videos[0].projectId, savedBriefState.projects.find(p => p.name === "Wealth Factory").id);
  assert.notEqual(savedBriefState.videos[0].projectId, savedBriefState.projects.find(p => p.name === "Ranked Arena").id);

  await page.locator('[data-scene="0"]').fill("Narration de scène modifiée pour le test.");
  await page.locator('[data-duration="0"]').fill("9");
  await page.locator('[data-visual="0"]').fill("Plan rapproché sur un carnet de budget, mouvement lent de caméra.");
  await page.locator('[data-transition="0"]').selectOption("fade");
  await page.locator("#saveScenes").click();
  dialogMessages.length = 0;
  let state = await page.evaluate(() => JSON.parse(localStorage.getItem("clipo.studio.v1")));
  let scene = state.videos[0].scenes[0];
  assert.equal(scene.text, "Narration de scène modifiée pour le test.");
  assert.equal(scene.duration, 9);
  assert.equal(scene.visualPrompt, "Plan rapproché sur un carnet de budget, mouvement lent de caméra.");
  assert.equal(scene.transition, "fade");

  const beforeSplitCount = await page.locator("[data-scene]").count();
  await page.locator("#timelinePlayhead").evaluate(el => { el.value = "2.5"; el.dispatchEvent(new Event("input", { bubbles: true })); });
  await page.locator('[data-split="0"]').click();
  assert.equal(await page.locator("[data-scene]").count(), beforeSplitCount + 1);
  const splitState = await page.evaluate(() => JSON.parse(localStorage.getItem("clipo.studio.v1")));
  assert.equal(splitState.videos[0].scenes[0].duration, 2.5);
  assert.equal(splitState.videos[0].scenes[1].duration, 6.5);
  assert.ok(splitState.videos[0].scenes[0].text.length > 0);
  assert.ok(splitState.videos[0].scenes[1].text.length > 0);
  await page.locator("#undoScenes").click();
  assert.equal(await page.locator("[data-scene]").count(), beforeSplitCount);

  await page.locator("#addScene").click();
  assert.equal(await page.locator("[data-scene]").count(), 5);
  await page.locator('[data-duplicate="0"]').click();
  assert.equal(await page.locator("[data-scene]").count(), 6);
  await page.locator('[data-delete="1"]').click();
  assert.equal(await page.locator("[data-scene]").count(), 5);

  await page.getByRole("button", { name: "Importer un média" }).click();
  await page.locator("#mediaInput").setInputFiles({
    name: "clipo-test-music.wav",
    mimeType: "audio/wav",
    buffer: makeWav()
  });
  await page.waitForFunction(() => {
    const s = JSON.parse(localStorage.getItem("clipo.studio.v1") || "{}");
    return (s.assets || []).some(a => (a.type || "").startsWith("audio/"));
  });
  await page.locator('.nav[data-page="library"]').click();
  await page.locator("#assetSearch").fill("clipo-test");
  assert.equal(await page.locator("#assetList .activityrow").count(), 1);
  await page.locator("#assetSearch").fill("introuvable");
  assert.match(await page.locator("#assetList").textContent(), /Aucun fichier ne correspond/i);
  await page.locator("#assetSearch").fill("");
  await page.locator("#assetType").selectOption("audio");
  assert.equal(await page.locator("#assetList .activityrow").count(), 1);
  await page.locator("#assetType").selectOption("image");
  assert.match(await page.locator("#assetList").textContent(), /Aucun fichier ne correspond/i);
  await page.locator("#assetType").selectOption("all");
  await page.locator("#assetSort").selectOption("name");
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
  await page.waitForFunction(() => document.getElementById("subtitleStatus").textContent.includes("sous-titres validés"));
  assert.equal(await page.locator('[data-cue-text="0"]').inputValue(), "Bonjour Clipo");
  assert.equal(await page.locator(".timeline-subtitle-cue").count(), 1);
  assert.ok(await page.locator("[data-subtitle-track]").evaluate(el => el.getBoundingClientRect().width > 100));
  await page.locator('[data-cue-text="0"]').fill("Bonjour Clipo modifié");
  await page.locator('[data-cue-start="0"]').evaluate(el => { el.value = "500"; el.dispatchEvent(new Event("change", { bubbles: true })); });
  const editedSrt = "1\n00:00:00,500 --> 00:00:01,000\nBonjour Clipo modifié\n";
  await page.waitForFunction(expected => JSON.parse(localStorage.getItem("clipo.studio.v1")).subtitles === expected, editedSrt);
  assert.equal(await page.evaluate(() => JSON.parse(localStorage.getItem("clipo.studio.v1")).subtitles), editedSrt);
  assert.match(await page.locator(".timeline-subtitle-cue").getAttribute("title"), /00:00:00,500/);
  await page.locator(".timeline-subtitle-cue").click();
  assert.equal(await page.locator("#timelinePlayhead").inputValue(), "0.5");
  assert.equal(await page.evaluate(() => document.activeElement?.dataset?.cueStart), "0");
  await page.evaluate(() => {
    const cue = document.querySelector(".timeline-subtitle-cue");
    const track = document.querySelector("[data-subtitle-track]");
    const transfer = new DataTransfer();
    cue.dispatchEvent(new DragEvent("dragstart", { bubbles: true, dataTransfer: transfer }));
    const rect = track.getBoundingClientRect();
    const x = rect.left + rect.width * 0.4;
    track.dispatchEvent(new DragEvent("dragover", { bubbles: true, cancelable: true, dataTransfer: transfer, clientX: x }));
    track.dispatchEvent(new DragEvent("drop", { bubbles: true, cancelable: true, dataTransfer: transfer, clientX: x }));
  });
  const expectedMovedStart = String(Math.round(Number(await page.locator("#timelinePlayhead").getAttribute("max")) * 400));
  await page.waitForFunction(expected => document.querySelector('[data-cue-start="0"]')?.value === expected, expectedMovedStart);
  assert.equal(await page.locator('[data-cue-start="0"]').inputValue(), expectedMovedStart);
  assert.ok(await page.evaluate(expected => JSON.parse(localStorage.getItem("clipo.studio.v1")).subtitles.includes(expected), formatSrtTime(Number(expectedMovedStart))));

  await page.locator("#addSubtitleCue").click();
  assert.equal(await page.locator("[data-cue-text]").count(), 2);
  await page.locator('[data-cue-delete="1"]').click();
  assert.equal(await page.locator("[data-cue-text]").count(), 1);
  const downloads = [];
  page.on("download", item => downloads.push(item));
  await page.locator("#exportProject").click();
  await page.waitForFunction(() => JSON.parse(localStorage.getItem("clipo.studio.v1") || "{}").exports >= 2);
  await delay(250);
  const names = downloads.map(item => item.suggestedFilename());
  const briefDownload = downloads.find(item => item.suggestedFilename().endsWith(".json"));
  const musicDownload = downloads.find(item => item.suggestedFilename() === "clipo-test-music.wav");
  assert.ok(briefDownload, "Brief JSON missing from exports: " + names.join(", "));
  assert.ok(musicDownload, "Selected music missing from exports: " + names.join(", ") + " dialogs=" + dialogMessages.join(" | "));
  assert.equal(downloads.length, 2, "Expected exactly the brief JSON and selected music");
  assert.deepEqual(dialogMessages, [], "Unexpected export warning dialog");
  const exportedBrief = JSON.parse(await readFile(await briefDownload.path(), "utf8"));
  assert.equal(exportedBrief.audioMix.musicAssetId, audioId);
  assert.equal(exportedBrief.audioMix.musicGain, 22);
  assert.equal(exportedBrief.musicAsset.name, "clipo-test-music.wav");
  assert.equal(exportedBrief.subtitles, editedSrt);
  assert.equal(exportedBrief.scenes[0].visualPrompt, "Plan rapproché sur un carnet de budget, mouvement lent de caméra.");
  assert.equal(musicDownload.suggestedFilename(), "clipo-test-music.wav");

  const downloadPromise = page.waitForEvent("download");
  await page.locator("#exportSrt").click();
  const download = await downloadPromise;
  const file = await download.path();
  assert.equal(await readFile(file, "utf8"), editedSrt);

  await page.locator("#srtInput").setInputFiles({
    name: "clipo-test.vtt", mimeType: "text/vtt", buffer: Buffer.from("WEBVTT\n\n00:01.000 --> 00:02.500\nFormat WebVTT court\n")
  });
  await page.waitForFunction(() => JSON.parse(localStorage.getItem("clipo.studio.v1")).subtitles.includes("00:00:01,000 --> 00:00:02,500"));
  assert.equal(await page.locator('[data-cue-text="0"]').inputValue(), "Format WebVTT court");

  console.log("CLIPO_BROWSER_E2E_OK: source research UI, 3 hook variants, brief save, scene edit/duplicate/delete, music preview/gain persistence, timed subtitle cue editing/add/delete, SRT/VTT import and SRT export");
} finally {
  if (browser) await browser.close();
  server.kill("SIGTERM");
}
