// Browser check: examples, own files, breakages, hostile input, accessibility. `npm run preview` first.
import { mkdirSync, writeFileSync } from "node:fs";
import AxeBuilder from "@axe-core/playwright";
import { chromium } from "playwright";

const URL_ = process.env.URL_ ?? "http://localhost:4173/";
const SHOTS = process.env.SHOTS ?? "/tmp/shots/ds";
mkdirSync(SHOTS, { recursive: true });
const browser = await chromium.launch();
const errors = [];
let failures = 0;
const expect = (ok, what) => { console.log(`${ok ? "ok  " : "FAIL"} ${what}`); if (!ok) failures += 1; };

async function page(options) {
  const context = await browser.newContext(options);
  const p = await context.newPage();
  p.on("pageerror", (e) => errors.push(e.message));
  p.on("console", (m) => m.type() === "error" && errors.push(m.text()));
  await p.goto(URL_);
  return p;
}
const verdict = async (p) => { await p.locator("h2").waitFor({ timeout: 90000 }); return p.locator("h2").innerText(); };
const audit = async (p, what) => {
  const { violations } = await new AxeBuilder({ page: p }).analyze();
  expect(violations.length === 0, `accessibility ${what}: ${violations.map((v) => `${v.id} ${v.nodes[0].target}`).join("; ")}`);
};

const p = await page({ viewport: { width: 1360, height: 900 } });
await p.screenshot({ path: `${SHOTS}/start.png` });
await audit(p, "start");
await p.getByRole("button", { name: /COVID-19/ }).click();
expect(/would break/.test(await verdict(p)), "covid example reports problems");
await p.waitForTimeout(1800);
await p.locator(".ribbon").nth(3).hover();
await p.screenshot({ path: `${SHOTS}/covid.png`, fullPage: true });
await audit(p, "result light");

await p.getByRole("button", { name: /airports/ }).click();
await p.waitForTimeout(3000);
await p.getByRole("button", { name: "swap two columns" }).click();
await p.waitForTimeout(2500);
await p.getByRole("button", { name: "garble the accents" }).click();
await p.waitForTimeout(3000);
expect(await p.locator(".findings li").count() >= 2, "breaking the airport file is reported");
await p.screenshot({ path: `${SHOTS}/airports.png`, fullPage: true });
await p.getByRole("button", { name: /theme/ }).click();
await p.waitForTimeout(300);
await p.screenshot({ path: `${SHOTS}/airports-dark.png`, fullPage: true });
await audit(p, "result dark");

// Own files, including unusual and hostile ones.
const slots = () => p.locator("input[type=file]");
const file = (name, body) => ({ name, mimeType: "text/csv", buffer: Buffer.from(body) });
async function own(good, fresh) {
  await p.reload();
  await slots().nth(1).setInputFiles(good);
  await slots().nth(0).setInputFiles(fresh);
  await p.locator("h2, .failed").first().waitFor({ timeout: 90000 });
  return p.locator("main").innerText();
}
const ok = "id,name\n1,a\n2,b\n";
expect(/Nothing|look/.test(await own(file("g.csv", ok), file("n.csv", ok))), "same file twice");
expect(/did not work/.test(await own(file("g.csv", ok), file("n.csv", ""))), "empty file gives a message");
expect(/did not work/.test(await own(file("g.csv", ok), file("n.png", "\u0089PNG\u0000\u0001"))), "wrong type gives a message");
expect(/did not work/.test(await own(file("g.csv", ok), file("n.csv", Buffer.from([0xff, 0xfe, 0x00, 0x41])))), "binary gives a message");
const hostile = 'id,<img src=x onerror=alert(1)>\n1,"<script>alert(2)</script>"\n';
await own(file("g.csv", ok), file("n.csv", hostile));
expect(await p.locator("main img, main script").count() === 0, "markup in a file stays text");
const wide = (v) => `${Array.from({ length: 120 }, (_, i) => `c${i}`)}\n${Array(120).fill(v)}\n`;
await own(file("g.csv", wide(1)), file("n.csv", wide(2)));
expect(await p.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), "120 columns do not widen the page");
const big = `n,city\n${Array.from({ length: 200000 }, (_, i) => `${i},Delhi`).join("\n")}\n`;
const started = Date.now();
await own(file("g.csv", big), file("n.csv", big));
console.log(`info 200,000 rows took ${((Date.now() - started) / 1000).toFixed(1)} s`);

const phone = await page({ viewport: { width: 375, height: 760 }, reducedMotion: "reduce" });
await phone.getByRole("button", { name: /COVID-19/ }).click();
await verdict(phone);
await phone.waitForTimeout(1200);
expect(await phone.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), "no sideways scroll on a phone");
await phone.screenshot({ path: `${SHOTS}/phone.png`, fullPage: true });
await phone.locator(".ribbon").first().focus();
await phone.keyboard.press("ArrowDown");
expect(/Row \d+/.test(await phone.locator(".readout").innerText()), "arrow keys read rows");

expect(errors.length === 0, `no page errors ${errors.slice(0, 3).join(" | ")}`);
await browser.close();
process.exit(failures ? 1 : 0);
