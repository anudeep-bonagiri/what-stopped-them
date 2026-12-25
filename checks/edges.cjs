// edges: what a judge tries next. Phone 390 px, nothing chosen, a wrong link, counts down or slow, twice in a row.
// Run: BASE_URL=http://localhost:5173 PLAYWRIGHT=/path/to/playwright node checks/edges.cjs
const { chromium } = require(process.env.PLAYWRIGHT || 'playwright');
const BASE = process.env.BASE_URL || 'http://localhost:5173';
const short = (s) => String(s).replace(/\x1b\[\d+m/g, '').replace(/\s+/g, ' ').slice(0, 140);

(async () => {
  const browser = await chromium.launch({ channel: 'chrome' });
  const fails = [];
  let passed = 0;
  const step = async (name, fn) => {
    const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
    const page = await ctx.newPage();
    const errors = [];
    page.on('pageerror', (e) => errors.push(e.message));
    try {
      const bad = await fn(page, ctx);
      if (bad) fails.push(`${name}: expected ${bad[0]}; saw ${short(bad[1])}`);
      else if (errors.length) fails.push(`${name}: expected no script error; saw ${short(errors[0])}`);
      else passed++;
    } catch (e) { fails.push(`${name}: ${short(e.message)}`); }
    await ctx.close();
  };
  const open = (page, path = '/') => page.goto(BASE + path, { waitUntil: 'networkidle', timeout: 15000 });
  const rows = (page) => page.locator('table tbody tr');
  const main = (page) => page.locator('[data-main]:visible');
  const table = async (page) => (await rows(page).allInnerTexts()).join('|');

  await step('first phone screen', async (page) => {
    await open(page);
    const words = await page.evaluate(() => {
      let n = 0;
      const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
      for (let t = w.nextNode(); t; t = w.nextNode()) {
        const el = t.parentElement;
        const r = el.getBoundingClientRect();
        if (el.closest('option') || !r.width || r.top >= innerHeight || r.bottom <= 0) continue;
        n += t.textContent.trim().split(/\s+/).filter(Boolean).length;
      }
      return n;
    });
    if (words > 60) return ['at most 60 words on the first phone screen', `${words} words`];
    if ((await main(page).count()) !== 1) return ['one main button ([data-main]) on the first screen', `${await main(page).count()}`];
    await main(page).click();
    await rows(page).first().waitFor({ timeout: 5000 }).catch(() => {});
    if (!(await rows(page).count())) return ['the main button alone to reach a result table', 'no rows'];
  });
  await step('390 px wide', async (page) => {
    await open(page);
    await main(page).click({ timeout: 4000 });
    await rows(page).first().waitFor({ timeout: 5000 });
    const wide = await page.evaluate(() => Math.max(document.documentElement.scrollWidth, ...[...document.querySelectorAll('table tbody td, table thead th')].map((e) => e.getBoundingClientRect().right)));
    if (wide > 391) return ['nothing wider than 390 px, table included', `${Math.round(wide)} px`];
  });
  await step('wrong link', async (page) => {
    await open(page, '/?team=zzz&push=Q%7C999%7Cfull&response=nope');
    const note = await page.locator('[role=alert]').allInnerTexts();
    if (!note.length) return ['a plain notice that the link does not match a team', await page.locator('body').innerText()];
    if (!(await page.locator('select').count())) return ['the picker still usable', 'no select'];
  });
  await step('counts down', async (page) => {
    await page.route('**/pooled.json', (r) => r.fulfill({ status: 503, body: 'down' }));
    await open(page);
    const body = await page.locator('body').innerText();
    const retry = page.getByRole('button', { name: /try again/i });
    if (/make build/.test(body) || !(await retry.count())) return ["a plain 'could not load' notice with a Try again button, no developer commands", body];
    await page.unroute('**/pooled.json');
    await retry.click();
    await page.locator('select').waitFor({ timeout: 5000 });
  });
  await step('counts slow', async (page) => {
    await page.route('**/pooled.json', async (r) => { await new Promise((ok) => setTimeout(ok, 2500)); r.continue(); });
    await page.goto(BASE, { waitUntil: 'commit' });
    await page.getByText(/loading/i).first().waitFor({ timeout: 2000 });
    await main(page).waitFor({ timeout: 8000 });
  });
  await step('map image blocked', async (page) => {
    await page.route(/valorant-api\.com/, (r) => r.abort());
    await open(page);
    await main(page).click({ timeout: 4000 });
    await rows(page).first().waitFor({ timeout: 5000 });
  });
  await step('twice in a row', async (page) => {
    await open(page);
    await main(page).click({ timeout: 4000 });
    await rows(page).first().waitFor({ timeout: 5000 });
    const first = await table(page);
    const sel = page.locator('select').first();
    const start = await sel.inputValue();
    await sel.selectOption({ index: 3 });
    if (await page.locator('tr.on').count()) return ['no response left selected after changing team', 'a selected row'];
    await sel.selectOption(start);
    await page.locator('button').filter({ hasText: /\b[ABC] site\b/ }).first().click();
    await rows(page).first().waitFor({ timeout: 5000 });
    const again = await table(page);
    if (first !== again) return ['the same table the second time', `${short(first)} then ${short(again)}`];
  });
  await step('where they went next', async (page) => {
    await open(page);
    await main(page).click({ timeout: 4000 });
    await rows(page).first().waitFor({ timeout: 5000 });
    const next = page.locator('[data-next]');
    if (!(await next.count())) return ["a line on where this team went when the push did not plant, or 'too few rounds to tell'", 'no such line'];
    const t = await next.innerText();
    if (!/too few rounds to tell|\d+ of \d+/.test(t)) return ['counts or too few rounds to tell', t];
  });
  await browser.close();
  if (fails.length) { console.log(`edges FAIL: ${fails.length} of ${fails.length + passed} failed. ${fails.join(' || ')}`); process.exit(1); }
  console.log(`edges PASS: ${passed} of ${passed} at 390 px: first screen, width, wrong link, counts down, counts slow, map image blocked, twice in a row, where they went next`);
})();
