import { spawn } from "node:child_process";
import { setTimeout as sleep } from "node:timers/promises";
import { chromium } from "playwright";

const OUT = "/private/var/folders/_x/sxrc5jfs0jj6m_vw61z5q2jc0000gn/T/opencode";
const PORT = 4179;
const URL = `http://127.0.0.1:${PORT}/`;

const server = spawn("npx", ["vite", "preview", "--port", String(PORT), "--strictPort", "--host", "127.0.0.1"], {
  stdio: "ignore",
  detached: true,
});

let browser;
const problems = [];

try {
  for (let i = 0; i < 60; i += 1) {
    try {
      const res = await fetch(URL);
      if (res.ok) break;
    } catch {
      /* not up yet */
    }
    await sleep(250);
  }

  browser = await chromium.launch({ channel: "chrome", headless: true, args: ["--use-angle=metal"] });
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2 });

  page.on("pageerror", (err) => problems.push(`pageerror: ${err.message}`));
  page.on("console", (msg) => {
    if (msg.type() === "error") problems.push(`console: ${msg.text()}`);
  });

  await page.goto(URL, { waitUntil: "networkidle" });
  await page.waitForSelector("#splash.done", { state: "attached", timeout: 15000 });
  await sleep(900);
  await page.screenshot({ path: `${OUT}/web-title.png` });

  await page.click("#howto-btn");
  await sleep(350);
  await page.screenshot({ path: `${OUT}/web-rules.png` });
  const rulesOpen = await page.isVisible("#rules .modal-card");
  if (!rulesOpen) problems.push("rules modal did not open");
  await page.click("#rules-done");
  await sleep(300);

  await page.click("#play-btn");
  await sleep(500);
  await page.screenshot({ path: `${OUT}/web-menu.png` });

  await page.click("#mode-row button:nth-child(2)");
  await page.click("#start-btn");
  await sleep(3400);
  const state = await page.evaluate(() => {
    const s = window.__seekdepth.session();
    return {
      phase: s.phase,
      player: s.currentPlayer,
      size: s.gridSize,
      cells: s.cube.alive.flat(2).filter(Boolean).length,
      front: s.front,
    };
  });
  console.log("after start:", JSON.stringify(state));
  await page.screenshot({ path: `${OUT}/web-game.png` });

  const box = await page.locator("#board").boundingBox();
  const cx = box.x + box.width / 2;
  const cy = box.y + box.height / 2;

  await page.keyboard.press("ArrowRight");
  await sleep(500);
  const rotated = await page.evaluate(() => window.__seekdepth.session().front);
  console.log("front after ArrowRight:", JSON.stringify(rotated));
  if (rotated[0] !== -1 || rotated[2] !== 0) problems.push("ArrowRight did not rotate the cube");

  await page.mouse.move(cx, cy);
  await sleep(120);
  await page.screenshot({ path: `${OUT}/web-hover.png` });
  await page.mouse.click(cx, cy);
  await sleep(250);
  await page.screenshot({ path: `${OUT}/web-selected.png` });

  const selected = await page.evaluate(() => window.__seekdepth.session().selected);
  console.log("selected:", JSON.stringify(selected));

  await page.mouse.click(cx, cy);
  await sleep(1400);
  const afterClear = await page.evaluate(() => {
    const s = window.__seekdepth.session();
    return { scores: s.scores, removed: s.removedCells.length, player: s.currentPlayer };
  });
  console.log("after clear:", JSON.stringify(afterClear));
  await page.screenshot({ path: `${OUT}/web-cleared.png` });

  await page.keyboard.down("Shift");
  await sleep(300);
  await page.screenshot({ path: `${OUT}/web-xray.png` });

  const beforeXrayClick = await page.evaluate(() => window.__seekdepth.session().scores.slice());
  const target = await page.evaluate(() => {
    const r = window.__seekdepth.renderer;
    const box = document.querySelector("canvas").getBoundingClientRect();
    for (let gy = 0.2; gy <= 0.8; gy += 0.04) {
      for (let gx = 0.2; gx <= 0.8; gx += 0.04) {
        const x = box.left + box.width * gx;
        const y = box.top + box.height * gy;
        if (r.pick(x, y)) return { x, y };
      }
    }
    return null;
  });
  if (!target) problems.push("could not find a pickable block while see-through");
  else {
    await page.mouse.click(target.x, target.y);
    await sleep(250);
    await page.mouse.click(target.x, target.y);
    await sleep(1400);
  }
  const afterXrayClick = await page.evaluate(() => window.__seekdepth.session().scores.slice());
  const xrayRemoved =
    afterXrayClick[0] + afterXrayClick[1] > beforeXrayClick[0] + beforeXrayClick[1];
  console.log("click while x-ray:", JSON.stringify({ beforeXrayClick, afterXrayClick, target }));
  if (!xrayRemoved) problems.push("could not click while the cube was see-through");

  await page.keyboard.up("Shift");
  await sleep(200);
  const xrayOff = await page.evaluate(() => window.__seekdepth.session().showClearedOnly);
  if (xrayOff) problems.push("x-ray stayed on after releasing shift");

  if (state.phase !== "playing") problems.push(`phase was ${state.phase}`);
  if (!selected) problems.push("clicking the board did not select a cell");
  if (afterClear.removed === 0) problems.push("clicking twice removed nothing");
} catch (error) {
  problems.push(`fatal: ${error.message}`);
} finally {
  if (browser) await browser.close();
  try {
    process.kill(-server.pid);
  } catch {
    server.kill();
  }
}

if (problems.length) {
  console.error("PROBLEMS:\n" + problems.join("\n"));
  process.exit(1);
}
console.log("SMOKE OK");
