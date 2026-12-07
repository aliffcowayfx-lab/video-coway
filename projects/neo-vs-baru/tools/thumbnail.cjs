// Screenshot thumbnail.html -> output/thumbnail-tiktok.jpg (1080x1920) + output/thumbnail-grid-3x4.jpg (profile-grid crop)
const { chromium } = require("playwright");
const { execFileSync } = require("node:child_process");
const path = require("node:path");
const root = path.dirname(__dirname);
(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  await page.goto("file://" + path.join(root, "thumbnail.html"));
  await page.evaluate(() => document.fonts.ready);
  await page.waitForTimeout(300);
  const png = path.join(root, "work", "thumbnail.png");
  await page.screenshot({ path: png });
  await browser.close();
  const ff = (...a) => execFileSync("ffmpeg", ["-loglevel", "error", "-y", ...a]);
  ff("-i", png, "-q:v", "2", path.join(root, "output", "thumbnail-tiktok.jpg"));
  ff("-i", png, "-vf", "crop=1080:1440:0:240", "-q:v", "2", path.join(root, "output", "thumbnail-grid-3x4.jpg"));
  console.log("thumbnail written");
})();
