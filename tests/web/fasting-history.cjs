const assert = require("node:assert/strict");
const { before, after, test } = require("node:test");
const { chromium } = require("playwright");

const origin = "http://127.0.0.1:" + (process.env.WEB_TEST_PORT || "3000");
let browser;
before(async () => { browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH }); });
after(async () => { await browser?.close(); });

async function openFasting(t, path, days) {
  const page = await browser.newPage({ viewport: { width: 320, height: 700 }, timezoneId: "Europe/Moscow" });
  const errors = [];
  const events = [];
  let completed = 0;
  page.on("pageerror", e => errors.push(e.message));
  t.after(async () => {
    await page.close();
    assert.deepEqual(errors, []);
  });
  await page.route("**/*", route => {
    const url = new URL(route.request().url());
    if (url.origin !== origin) return route.abort();
    if (!url.pathname.startsWith("/api/")) return route.continue();
    if (url.pathname === "/api/fasting/history") return route.fulfill({ json: events });
    if (url.pathname === "/api/prayers") return route.fulfill({ json: [] });
    if (url.pathname === "/api/fasting") {
      if (route.request().method() === "PATCH") {
        completed = days;
        return route.fulfill({ status: 409, json: { detail: "fasting_totals_conflict" } });
      }
      return route.fulfill({ json: {
        fasting_missed_days: days, fasting_completed_days: completed, fasting_remaining_days: days - completed,
      } });
    }
    return route.fulfill({ json: { role: "user", username: "Тест", gender: "male", is_registered: true } });
  });
  await page.goto(origin + "/ru/" + path);
  const open = page.getByRole("button", { name: "История постов" });
  const history = page.getByRole("dialog", { name: "История постов" });
  return { page, open, history, events };
}

test("После сброса история постов доступна на главной, отдельно от намазов", async t => {
  const { page, open, history, events } = await openFasting(t, "dashboard", 0);
  await open.click();
  await history.getByText(/новые отметки о постах/).waitFor();
  await page.keyboard.press("Escape");
  await history.waitFor({ state: "hidden" });
  events.push({
    id: 2, source: "bot", action: "reset", missed_before: 2, missed_after: 0,
    completed_before: 1, completed_after: 0, created_at: "2026-01-01T22:30:00Z",
  }, {
    id: 1, source: "web", action: "missed", missed_before: 1, missed_after: 2,
    completed_before: 1, completed_after: 1, created_at: "2026-01-01T22:29:00Z",
  });
  await open.click();
  const first = history.getByRole("listitem").first();
  await first.getByText("Счётчики обнулены").waitFor();
  assert.match(await first.innerText(), /Бот · 01:30/);
  assert.deepEqual(await first.locator("dd [aria-hidden=true]").allInnerTexts(), ["2 → 0", "1 → 0", "1 → 0"]);
  const second = history.getByRole("listitem").last();
  assert.match(await second.innerText(), /Сайт · 01:29/);
  assert.deepEqual(await second.locator("dd [aria-hidden=true]").allInnerTexts(), ["1 → 2", "0 → 1"]);
  assert.equal(await history.evaluate(el => el.scrollWidth <= el.clientWidth), true);
});

test("На странице постов видны отмена и актуальный остаток при одновременной отметке", async t => {
  const { page, open, history, events } = await openFasting(t, "fasting", 1);
  const plus = page.getByRole("button", { name: "+1 Восполнить", exact: true });
  await plus.click();
  await page.getByText(/Данные уже изменились/).waitFor();
  await page.waitForFunction(() => Array.from(document.querySelectorAll("button")).some(b => b.textContent === "+1 Восполнить" && b.disabled));
  events.push({
    id: 1, source: "web", action: "completed", missed_before: 1, missed_after: 1,
    completed_before: 1, completed_after: 0, created_at: "2026-01-01T22:30:00Z",
  });
  await open.click();
  await history.getByText("Отмена восполнения").waitFor();
  assert.deepEqual(await history.locator("dd [aria-hidden=true]").allInnerTexts(), ["1 → 0", "0 → 1"]);
});

for (const path of ["dashboard", "fasting"]) {
  test(`${path} — минус добавляет пропуск, плюс восполняет день`, async t => {
    const { page } = await openFasting(t, path, 0);
    const miss = page.getByRole("button", { name: "−1 Пропуск", exact: true });
    const complete = page.getByRole("button", { name: "+1 Восполнить", exact: true });
    await miss.waitFor();
    assert.equal(await complete.isDisabled(), true);
    const writes = [];
    let missed = 0, completed = 0;
    await page.route(/\/api\/fasting(\/missed)?$/, route => {
      const req = route.request();
      if (req.method() !== "GET") {
        const { change } = req.postDataJSON();
        const endpoint = new URL(req.url()).pathname;
        writes.push([req.method(), endpoint, change]);
        if (endpoint.endsWith("missed")) missed += change;
        else completed += change;
      }
      return route.fulfill({ json: {
        fasting_missed_days: missed, fasting_completed_days: completed, fasting_remaining_days: missed - completed,
      } });
    });
    await miss.click();
    await complete.click();
    await miss.click();
    await page.getByText("2", { exact: true }).first().waitFor();
    assert.deepEqual(writes, [
      ["POST", "/api/fasting/missed", 1], ["PATCH", "/api/fasting", 1], ["POST", "/api/fasting/missed", 1],
    ]);
    assert.deepEqual([missed, completed], [2, 1]);
  });
}

test("Черновик переживает отметку, устаревшие числа нельзя сохранить", async t => {
  const { page } = await openFasting(t, "dashboard", 0);
  const button = name => page.getByRole("region", { name: "Посты" }).getByRole("button", { name, exact: true });
  const writes = [];
  let missed = 0;
  await page.route("**/api/fasting**", route => {
    const req = route.request();
    if (req.url().endsWith("/calculate/by-years")) {
      return route.fulfill({ json: { fasting_days: req.postDataJSON().years * 30 } });
    }
    if (req.method() === "POST") missed++;
    if (req.method() === "PUT") {
      writes.push(req.postDataJSON());
      missed = req.postDataJSON().missed;
    }
    return route.fulfill({ json: {
      fasting_missed_days: missed, fasting_completed_days: 0, fasting_remaining_days: missed,
    } });
  });
  await button("Расчёт по количеству лет").click();
  await button("Рассчитать").click();
  const save = button("Сохранить расчёт");
  await save.waitFor();
  const years = page.getByRole("spinbutton");
  await years.fill("2");
  assert.equal(await save.count(), 0);
  await button("−1 Пропуск").click();
  await page.waitForFunction(() => Array.from(document.querySelectorAll("button")).some(b => b.textContent === "+1 Восполнить" && !b.disabled));
  assert.equal(await years.inputValue(), "2");
  await button("Рассчитать").click();
  await save.click();
  await save.waitFor({ state: "hidden" });
  assert.deepEqual(writes, [{ missed: 60, expected_missed: 1, expected_completed: 0, reset_completed: false }]);
});
