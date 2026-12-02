import { spawn } from "node:child_process";
import { setTimeout as sleep } from "node:timers/promises";
import { chromium } from "playwright";

const OUT = "/private/var/folders/_x/sxrc5jfs0jj6m_vw61z5q2jc0000gn/T/opencode";
const PORT = 4185;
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
      if ((await fetch(URL)).ok) break;
    } catch {
      /* wait */
    }
    await sleep(250);
  }

  browser = await chromium.launch({ channel: "chrome", headless: true });

  // ---- desktop play-through to the endgame screen
  const page = await browser.newPage({ viewport: { width: 1280, height: 800 }, deviceScaleFactor: 1.5 });
  page.on("pageerror", (e) => problems.push(`pageerror: ${e.message}`));
  page.on("console", (m) => {
    if (m.type() === "error") problems.push(`console: ${m.text()}`);
  });

  await page.goto(URL, { waitUntil: "networkidle" });
  await page.waitForSelector("#splash.done", { state: "attached" });
  await page.click("#play-btn");
  await sleep(400);
  await page.click("#mode-row button:nth-child(2)");
  await page.click("#size-row button:nth-child(1)");
  await page.click("#start-btn");
  await sleep(3000);

  let moves = 0;
  for (; moves < 80; moves += 1) {
    const state = await page.evaluate(() => {
      const s = window.__seekdepth.session();
      if (s.gameOver) return { gameOver: true, cells: 0 };
      return { gameOver: false, cells: window.__seekdepth.selectableCells().length };
    });
    if (state.gameOver) break;
    await page.evaluate(() => {
      const s = window.__seekdepth.session();
      const normal = [-s.front[0], -s.front[1], -s.front[2]];
      const cells = window.__seekdepth.selectableCells();
      if (cells.length === 0) return;
      const target = cells[0];
      s.handleBoardClick(target, normal);
      s.handleBoardClick(target, normal);
    });
    await sleep(900);
  }

  const final = await page.evaluate(() => {
    const s = window.__seekdepth.session();
    return { gameOver: s.gameOver, scores: s.scores, wins: s.wins, removed: s.removedCells.length };
  });
  console.log("moves:", moves, "final:", JSON.stringify(final));
  await sleep(600);
  await page.screenshot({ path: `${OUT}/web-endgame.png` });
  const overlayVisible = await page.isVisible("#endgame");
  if (!overlayVisible) problems.push("endgame overlay never appeared");
  if (!final.gameOver) problems.push("game never ended");

  await page.click("#again-btn");
  await sleep(3000);
  const replay = await page.evaluate(() => {
    const s = window.__seekdepth.session();
    return { phase: s.phase, scores: s.scores, alive: s.cube.alive.flat(2).filter(Boolean).length };
  });
  console.log("replay:", JSON.stringify(replay));
  if (replay.phase !== "playing" || replay.scores[0] !== 0) problems.push("Play Again did not restart");

  // ---- tutorial + coach
  const tutPage = await browser.newPage({ viewport: { width: 1280, height: 800 } });
  tutPage.on("pageerror", (e) => problems.push(`tutorial pageerror: ${e.message}`));
  await tutPage.goto(URL, { waitUntil: "networkidle" });
  await tutPage.waitForSelector("#splash.done", { state: "attached" });
  await tutPage.click("#tutorial-btn");
  await sleep(1600);
  const tutStart = await tutPage.evaluate(() => {
    const s = window.__seekdepth.session();
    return {
      screen: window.__seekdepth.screen(),
      tutorial: s.tutorialMode,
      size: s.gridSize,
      player: s.currentPlayer,
      coach: !document.querySelector("#coach").classList.contains("hidden"),
    };
  });
  console.log("tutorial start:", JSON.stringify(tutStart));
  if (!tutStart.tutorial || tutStart.size !== 3) problems.push("tutorial did not start on a 3-cube");
  if (tutStart.screen !== "tutorial" || !tutStart.coach) problems.push("tutorial coach did not appear");
  await tutPage.screenshot({ path: `${OUT}/web-tutorial.png` });

  await tutPage.click("#coach-next");
  await sleep(250);
  await tutPage.keyboard.press("ArrowRight");
  await sleep(800);
  await tutPage.evaluate(() => {
    const s = window.__seekdepth.session();
    const normal = [-s.front[0], -s.front[1], -s.front[2]];
    const cells = window.__seekdepth.selectableCells();
    if (cells.length) {
      s.handleBoardClick(cells[0], normal);
      s.handleBoardClick(cells[0], normal);
    }
  });
  await sleep(2400);
  const tutAfter = await tutPage.evaluate(() => {
    const s = window.__seekdepth.session();
    return {
      step: document.querySelector("#coach-step")?.textContent,
      turns: s.stats.turns,
      removals: s.stats.removals,
      coach: !document.querySelector("#coach").classList.contains("hidden"),
    };
  });
  console.log("tutorial after move:", JSON.stringify(tutAfter));
  await tutPage.screenshot({ path: `${OUT}/web-tutorial-step.png` });
  if (tutAfter.removals === 0) problems.push("tutorial move cleared nothing");
  if (!tutAfter.coach) problems.push("coach disappeared mid-tutorial");

  await tutPage.click("#coach-skip");
  await sleep(600);
  const tutExit = await tutPage.evaluate(() => ({
    screen: window.__seekdepth.screen(),
    tutorial: window.__seekdepth.session().tutorialMode,
  }));
  console.log("tutorial exit:", JSON.stringify(tutExit));
  if (tutExit.screen !== "setup") problems.push("exiting the tutorial did not land on setup");

  // ---- one-player AI turn
  const aiPage = await browser.newPage({ viewport: { width: 1280, height: 800 } });
  await aiPage.goto(URL, { waitUntil: "networkidle" });
  await aiPage.waitForSelector("#splash.done", { state: "attached" });
  await aiPage.click("#play-btn");
  await sleep(300);
  await aiPage.click("#size-row button:nth-child(1)");
  await aiPage.click("#start-btn");
  await sleep(3000);
  let aiStart = await aiPage.evaluate(() => {
    const s = window.__seekdepth.session();
    return { removed: s.removedCells.length, player: s.currentPlayer };
  });
  if (aiStart.player === 0) {
    await aiPage.evaluate(() => {
      const s = window.__seekdepth.session();
      const normal = [-s.front[0], -s.front[1], -s.front[2]];
      const cells = window.__seekdepth.selectableCells();
      if (cells.length) {
        s.handleBoardClick(cells[0], normal);
        s.handleBoardClick(cells[0], normal);
      }
    });
    await sleep(1200);
    aiStart = await aiPage.evaluate(() => {
      const s = window.__seekdepth.session();
      return { removed: s.removedCells.length, player: s.currentPlayer };
    });
  }
  await sleep(12000);
  const aiEnd = await aiPage.evaluate(() => {
    const s = window.__seekdepth.session();
    return { removed: s.removedCells.length, player: s.currentPlayer, scores: s.scores };
  });
  console.log("ai before:", JSON.stringify(aiStart), "after:", JSON.stringify(aiEnd));
  if (aiEnd.removed <= aiStart.removed) problems.push("AI player never moved");
  if (aiEnd.player !== 0) problems.push("turn did not return to the human player");
  await aiPage.screenshot({ path: `${OUT}/web-ai.png` });

  // ---- mobile layout
  const mobile = await browser.newPage({
    viewport: { width: 390, height: 844 },
    deviceScaleFactor: 3,
    isMobile: true,
    hasTouch: true,
  });
  await mobile.goto(URL, { waitUntil: "networkidle" });
  await mobile.waitForSelector("#splash.done", { state: "attached" });
  await sleep(800);
  await mobile.screenshot({ path: `${OUT}/web-mobile-title.png` });
  await mobile.tap("#play-btn");
  await sleep(500);
  await mobile.screenshot({ path: `${OUT}/web-mobile-menu.png` });
  await mobile.tap("#start-btn");
  await sleep(3200);
  await mobile.screenshot({ path: `${OUT}/web-mobile-game.png` });

  await mobile.tap("#xray-btn");
  await sleep(500);
  await mobile.screenshot({ path: `${OUT}/web-mobile-xray.png` });
  const mobileXray = await mobile.evaluate(() => window.__seekdepth.session().showClearedOnly);
  if (!mobileXray) problems.push("the eye button did not enable see-through on mobile");
  await mobile.tap("#xray-btn");
  await sleep(300);
} catch (error) {
  problems.push(`fatal: ${error.stack ?? error.message}`);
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
console.log("PLAYTHROUGH OK");
