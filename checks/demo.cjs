// demo: a stranger picks an opponent and a push, reads a fair verdict per response, and opens a one-page plan.
// Reads everything off the screen at BASE_URL, then compares one row with /pooled.json from the same address.
// Hooks the page must carry: rows tr[data-response=<ability id>], push buttons button[data-push="<site>|<group>"],
// [data-team-line][data-n], canvas[data-team-rounds][data-offmap], [data-plan].
// Run: BASE_URL=http://localhost:5173 PLAYWRIGHT=/path/to/playwright node checks/demo.cjs
const { chromium } = require(process.env.PLAYWRIGHT || 'playwright');
const BASE = process.env.BASE_URL || 'http://localhost:5173';
const VERDICT = /held up|only cut plants|no clear effect|went worse|too few rounds/i;
const fail = (expected, saw) => { throw new Error(`expected ${expected}; saw ${String(saw).replace(/\s+/g, ' ').slice(0, 220)}`); };

(async () => {
  const browser = await chromium.launch({ channel: 'chrome' });
  const page = await browser.newPage({ viewport: { width: 1366, height: 900 } });
  try {
    await page.goto(BASE, { waitUntil: 'networkidle', timeout: 20000 });
    const select = page.locator('select').first();
    await select.waitFor({ timeout: 8000 });
    await select.selectOption({ index: 1 });
    const team = (await select.locator('option:checked').innerText()).replace(/\s*\(.*$/, '').trim();
    const pushBtn = page.locator('button').filter({ hasText: /\b[ABC] site\b/ }).first();
    await pushBtn.waitFor({ timeout: 5000 }).catch(() => fail(`push buttons for ${team}`, 'none'));
    await pushBtn.click();
    await page.locator('table tbody tr').first().waitFor({ timeout: 5000 });
    const rows = await page.locator('table tbody tr').allInnerTexts();
    const head = await page.locator('table thead').innerText();
    const responses = rows.filter((r) => !/^no response/i.test(r.trim()));
    if (!responses.length) fail('at least one response row', rows.join(' / '));
    const unnamed = responses.find((r) => !/^[A-Z][A-Za-z/]+ [^\t\n]*\([A-Z][^)]+\)/.test(r.trim()));
    if (unnamed) fail("every response named like 'Omen smoke (Dark Cover)'", unnamed);
    const noVerdict = responses.find((r) => !VERDICT.test(r));
    if (noVerdict) fail('a verdict on every response row (held up, only cut plants, no clear effect, went worse, too few rounds)', noVerdict);
    if (!/round win|won the round/i.test(head) || !/plant/i.test(head)) fail('table headed by round win next to plant rate', head);

    // one row against the served counts
    const pooled = await (await page.request.get(BASE + '/pooled.json')).json();
    const [site, group] = ((await pushBtn.getAttribute('data-push')) || '').split('|');
    const row = page.locator('tr[data-response]').filter({ hasText: /held up|only cut plants|no clear effect|went worse/i }).first();
    if (!(await row.count())) fail('a row with enough rounds for a verdict on the top push', responses.join(' / '));
    const slug = await row.getAttribute('data-response');
    const f = (pooled.fair || []).find((x) => x.site === site && String(x.group) === group && x.response === slug);
    if (!f) fail(`pooled.json fair entry for ${site} ${group} ${slug}`, 'none');
    const text = (await row.innerText()).replace(/\u2212/g, '-');
    const want = [f.n_resp, Math.round(f.win_gap), Math.round(f.win_range[0]), Math.round(f.win_range[1])];
    const nums = (text.match(/-?\d+/g) || []).map(Number);
    if (!want.every((w) => nums.includes(w)) || !text.toLowerCase().includes(f.verdict)) fail(`row ${slug} to show ${want.join(', ')} and '${f.verdict}'`, text);
    const grey = await row.evaluate((el) => Number(getComputedStyle(el).opacity));
    if ((f.verdict === 'no clear effect') !== (grey < 0.8)) fail('rows with no clear effect greyed out and others not', `${f.verdict} at opacity ${grey}`);

    const body = await page.locator('body').innerText();
    const line = page.locator('[data-team-line]');
    if (!(await line.count())) fail(`one line on how ${team} differs, or 'too few rounds to tell'`, 'no such line');
    const n = Number(await line.getAttribute('data-n'));
    const lineText = await line.innerText();
    if (n < 20 ? !/too few rounds to tell/i.test(lineText) : !lineText.includes(team)) fail(`team line for ${n} team rounds (under 20 says too few rounds to tell)`, lineText);
    if (!/Newest round[^\n]*\d{4}-\d{2}-\d{2}/.test(body)) fail("the date of the team's newest round", 'none');
    if (!/where the caster stood/i.test(body)) fail('the note that the data gives where the caster stood', 'none');
    const canvas = page.locator('canvas[data-team-rounds]');
    if (await canvas.count()) {
      const legend = await page.locator('.legend').innerText();
      if (!legend.includes(team) || !/all teams/i.test(legend)) fail(`map legend naming ${team} and the faint sample of all teams`, legend);
      if ((await canvas.getAttribute('data-offmap')) !== '0') fail('0 points drawn off the map image', await canvas.getAttribute('data-offmap'));
    } else if (!/not connected/i.test(body)) fail(`a map of ${team}'s rounds, or 'not connected'`, 'neither');

    await page.getByRole('button', { name: /plan/i }).first().click({ timeout: 4000 }).catch(() => fail('a button that opens the one-page plan', 'none'));
    const plan = page.locator('[data-plan]');
    await plan.waitFor({ timeout: 4000 });
    const planText = await plan.innerText();
    const esc = team.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    for (const [what, re] of [['the site', new RegExp(`\\b${site} site`, 'i')], ['the team', new RegExp(esc)], ['a verdict', VERDICT], ['round counts', /\d+ (of \d+ )?rounds/i], ['its limits', /does not|cannot/i]])
      if (!re.test(planText)) fail(`the plan to show ${what}`, planText);
    await page.setViewportSize({ width: 794, height: 1123 });
    await page.emulateMedia({ media: 'print' });
    const h = await page.evaluate(() => document.documentElement.scrollHeight);
    if (h > 1123) fail('the printed plan to fit one A4 page (1123 px)', `${h} px`);
    console.log(`demo PASS: ${team}, ${site} ${group}: ${responses.length} responses with verdicts, ${slug} '${f.verdict}' ${want.join('/')} equals pooled.json, plan prints on one page (${h} px)`);
    await browser.close();
  } catch (e) {
    console.log(`demo FAIL: ${e.message.split('\n')[0]}`);
    await browser.close();
    process.exit(1);
  }
})();
