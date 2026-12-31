import { createRequire } from "node:module";
import fs from "node:fs";
import path from "node:path";

const argv = process.argv.slice(2);
const url = new URL(argv.shift() || "http://localhost:3000");
if (!["http:", "https:"].includes(url.protocol)) throw new Error("需要 HTTP(S) 页面");
const options = {};
while (argv.length) {
  const key = argv.shift();
  if (!["--steps", "--baseline", "--out", "--chromium"].includes(key) || !argv.length)
    throw new Error("无效选项 " + key);
  options[key] = argv.shift();
}
const out = path.resolve(options["--out"] || ".ui-audit");
const baseline = options["--baseline"] && path.resolve(options["--baseline"]);
fs.mkdirSync(out, { recursive: true });
if (baseline && fs.realpathSync(baseline).toLowerCase() === fs.realpathSync(out).toLowerCase())
  throw new Error("基线目录不能作为输出目录");
const report = { timestamp: new Date().toISOString(), results: [], errors: [] };
const views = [["desktop", 1440, 900], ["tablet", 768, 1024], ["mobile", 390, 844]];

async function interact(page, steps) {
  for (const step of steps) {
    if (!step.selector) throw new Error("缺少 selector");
    const element = page.locator(step.selector);
    switch (step.action) {
      case "click": await element.click(); break;
      case "fill": await element.fill(step.value); break;
      case "visible": await element.waitFor({ state: "visible" }); break;
      case "text":
        await element.waitFor({ state: "visible" });
        if (!(await element.innerText()).includes(step.value)) throw new Error("文本断言失败 " + step.selector);
        break;
      default: throw new Error("未知交互步骤 " + step.action);
    }
  }
}

async function audit(browser, steps, view, width, height, colorScheme) {
  const name = view + "-" + width + "x" + height + "-" + colorScheme + ".png";
  const result = { name, errors: [], interactions: steps.length ? "pending" : "not-run" };
  report.results.push(result);
  const context = await browser.newContext({
    viewport: { width, height }, colorScheme, reducedMotion: "reduce", deviceScaleFactor: 1,
    isMobile: view !== "desktop", hasTouch: view !== "desktop",
  });
  try {
    const page = await context.newPage();
    page.setDefaultTimeout(10000);
    page.on("console", msg => { if (msg.type() === "error") result.errors.push(msg.text()); });
    page.on("pageerror", err => result.errors.push(err.message));
    page.on("response", res => {
      if (res.status() >= 400) result.errors.push("HTTP " + res.status() + " " + new URL(res.url()).pathname);
    });
    page.on("requestfailed", req => {
      if (!req.failure()?.errorText.includes("ERR_ABORTED"))
        result.errors.push("网络请求失败 " + new URL(req.url()).pathname);
    });
    const response = await page.goto(url.href, { waitUntil: "load", timeout: 30000 });
    if (!response?.ok()) throw new Error("目标页面加载失败");
    await page.evaluate(mode => {
      document.documentElement.classList.toggle("dark", mode === "dark");
      document.documentElement.style.colorScheme = mode;
    }, colorScheme);
    await interact(page, steps);
    if (steps.length) result.interactions = "passed";
    await page.evaluate(async () => { await document.fonts.ready; });
    result.horizontalOverflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
    if (result.horizontalOverflow) result.errors.push("页面横向溢出");
    const png = await page.screenshot({ fullPage: true, animations: "disabled", caret: "hide" });
    if (baseline) {
      const file = path.join(baseline, name);
      result.matchesBaseline = fs.existsSync(file) && png.equals(fs.readFileSync(file));
      if (!result.matchesBaseline) result.errors.push("缺少基线或 PNG 内容发生变化");
    }
    fs.writeFileSync(path.join(out, name), png);
    result.screenshot = name;
  } catch (error) {
    result.errors.push(error.message);
  } finally {
    await context.close();
  }
}

let browser;
try {
  const { chromium } = createRequire(import.meta.url)("playwright");
  const steps = options["--steps"] ? JSON.parse(fs.readFileSync(options["--steps"], "utf8")) : [];
  if (!Array.isArray(steps)) throw new Error("步骤必须为 JSON 数组");
  browser = await chromium.launch({ executablePath: options["--chromium"] });
  for (const view of views) {
    for (const mode of ["light", "dark"]) await audit(browser, steps, ...view, mode);
  }
} catch (error) {
  report.errors.push(error.code === "MODULE_NOT_FOUND" ?
    "缺少 Playwright，请确认后安装 playwright 和 Chromium" : error.message);
} finally {
  if (browser) await browser.close();
  report.passed = !report.errors.length && report.results.length === 6 && report.results.every(r => !r.errors.length);
  const file = path.join(out, "audit-report.json");
  fs.writeFileSync(file, JSON.stringify(report, null, 2));
  process.stdout.write(file + "\n");
  if (!report.passed) process.exitCode = 1;
}

