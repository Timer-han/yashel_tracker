const assert = require("node:assert/strict");
const { before, after, test } = require("node:test");
const { chromium } = require("playwright");

const origin = "http://127.0.0.1:" + (process.env.WEB_TEST_PORT || "3000");
let browser;
before(async () => { browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH }); });
after(async () => { await browser?.close(); });

async function openCalculator(t) {
  const page = await browser.newPage({ locale: "ru-RU", timezoneId: "Europe/Moscow", viewport: { width: 320, height: 700 } });
  const errors = [];
  const writes = [];
  let prayers = [];
  page.on("pageerror", error => errors.push(error.message));
  t.after(async () => {
    await page.close();
    assert.deepEqual(errors, []);
  });
  // Все запросы к API остаются в браузере. Для проверки формулы есть тесты FastAPI.
  await page.route("**/*", route => {
    const request = route.request();
    const url = new URL(request.url());
    if (url.origin !== origin) return route.abort();
    if (!url.pathname.startsWith("/api/")) return route.continue();
    if (["/api/profile", "/api/auth/me"].includes(url.pathname)) {
      return route.fulfill({ json: { role: "user", gender: "female", is_registered: true } });
    }
    if (url.pathname === "/api/prayers" && request.method() === "GET") {
      return route.fulfill({ json: prayers });
    }
    if (url.pathname === "/api/prayers" && request.method() === "PUT") {
      const { prayers: totals } = request.postDataJSON();
      writes.push(totals);
      prayers = Object.entries(totals).map(([prayer_type, total_missed]) => ({
        prayer_type, total_missed, completed: 0, remaining: total_missed,
      }));
      return route.fulfill({ json: { ok: true } });
    }
    return route.fulfill({ status: 422, json: { detail: "invalid" } });
  });
  await page.goto(origin + "/ru/prayers");
  const button = name => page.getByRole("button", { name, exact: true });
  const input = name => page.locator('[name="' + name + '"]');
  await button("По датам").waitFor();
  return { page, button, input, writes, save: button("Сохранить расчёт") };
}

test("Дробь и одиночный минус не дают сохранить старый результат", async t => {
  const { button, input, writes, save } = await openCalculator(t);
  await button("По намазам").click();
  await input("fajr").pressSequentially("1,5");
  assert.equal(await input("fajr").inputValue(), "1,5");
  assert.equal(await input("fajr").evaluate(el => el.checkValidity()), false);
  await button("Рассчитать").click();
  assert.equal(await save.count(), 0);
  await input("fajr").fill("25");
  await button("Рассчитать").click();
  await save.waitFor();
  await input("witr").pressSequentially("-");
  assert.equal(await save.count(), 0);
  await input("witr").fill("");
  await button("Рассчитать").click();
  await save.waitFor();
  // Повторная проверка перед записью, даже если браузер не сообщил об изменении.
  await input("witr").evaluate(el => { el.value = "-"; });
  await save.click();
  assert.equal(await save.count(), 0);
  assert.deepEqual(writes, []);
});

test("Перенос конца периода требует заново подтвердить отсутствие цикла", async t => {
  const { page, input, button } = await openCalculator(t);
  await page.locator("#maturity-date").fill("2015-01-01");
  const end = page.locator("#prayer-start-date");
  await end.fill("2017-05-30");
  await input("hayd").fill("5");
  await input("length").fill("28");
  await button("+ Роды").click();
  await input("event-1-begin").fill("2015-10-08");
  await input("event-1-end").fill("2016-07-14");
  await input("event-1-nifas").fill("40");
  await input("event-1-hayd").fill("3");
  await input("event-1-length").fill("28");
  await input("event-1-resume").fill("2017-05-30");
  await end.fill("2017-09-30");
  assert.equal(await end.evaluate(el => el.form.checkValidity()), false);
  await page.getByLabel("Нет, ещё не вернулись").click();
  const sent = page.waitForRequest("**/api/prayers/calculate/female-complex");
  await button("Рассчитать").click();
  assert.deepEqual((await sent).postDataJSON().births_data, [{
    conception_date: "2015-10-08", date: "2016-07-14", nifas_days: 40, cycle_resume_date: "2017-09-30",
  }]);
});

test("Ошибку в годе можно исправить, оба события сохраняются при смене режима", async t => {
  const { page, button, input } = await openCalculator(t);
  await button("+ Роды").click();
  await input("event-1-nifas").fill("40");
  await input("event-1-end").fill("20225-07-14");
  assert.equal(await input("event-1-end").evaluate(el => el.checkValidity()), false);
  await page.getByText(/Проверь год/).waitFor();
  await input("event-1-end").fill("2016-07-14");
  assert.equal(await page.getByText(/Проверь год/).count(), 0);
  await button("+ Роды").click();
  await input("event-2-end").fill("2018-02-01");
  await button("По дням").click();
  await input("days").fill("123");
  assert.equal(await input("days").evaluate(el => el.form.checkValidity()), true);
  await button("По датам").click();
  assert.equal(await input("event-1-end").inputValue(), "2016-07-14");
  assert.equal(await input("event-1-nifas").inputValue(), "40");
  assert.equal(await input("event-2-end").inputValue(), "2018-02-01");
  await button("По дням").click();
  assert.equal(await input("days").inputValue(), "123");
});

test("После сохранения виден остаток Иша сафар", async t => {
  const { page, button, input, save, writes } = await openCalculator(t);
  await button("По намазам").click();
  await input("isha_safar").fill("25");
  await button("Рассчитать").click();
  await save.click();
  const remaining = page.locator('li[aria-label="Иша сафар"] strong');
  await remaining.waitFor();
  assert.equal(await remaining.innerText(), "25");
  assert.deepEqual(writes, [{ isha_safar: 25 }]);
  await page.waitForFunction(() => {
    const rect = document.querySelector('li[aria-label="Иша сафар"] strong').getBoundingClientRect();
    return rect.top >= 0 && rect.bottom <= innerHeight;
  });
});

test("История сохраняет черновик, показывает местное время и догружает ранние записи", async t => {
  const { page, button, input } = await openCalculator(t);
  const events = Array.from({ length: 21 }, (_, index) => ({
    id: 21 - index, action: "add", prayer_type: "isha_safar", amount: 1,
    previous_value: 20 - index, new_value: 21 - index, created_at: "2026-01-01T22:30:00Z",
  }));
  events[20] = { ...events[20], action: "reset", prayer_type: "all", created_at: "2026-01-01T20:30:00Z" };
  const cursors = [];
  await page.route("**/api/prayers/history?*", route => {
    const params = new URL(route.request().url()).searchParams;
    // В dev React повторно запрашивает первую страницу. Сбой имитируем при догрузке.
    const cursor = params.get("before_id");
    if (cursor !== null || cursors.at(-1) !== null) cursors.push(cursor);
    if (cursors.length === 2) return route.fulfill({ status: 503, json: {} });
    const before = Number(params.get("before_id")) || Infinity;
    return route.fulfill({ json: events.filter(event => event.id < before).slice(0, Number(params.get("limit"))) });
  });
  await button("По намазам").click();
  await input("fajr").fill("3000");
  await button("История").click();
  const history = page.getByRole("dialog", { name: "История намазов" });
  const more = button("Показать более ранние записи");
  await more.waitFor();
  assert.equal(await history.getByRole("listitem").count(), 20);
  assert.match(await history.getByRole("heading", { level: 3 }).first().innerText(), /2 января 2026/);
  const item = history.getByRole("listitem").first();
  assert.match(await item.innerText(), /Иша сафар/);
  assert.match(await item.innerText(), /Восполнено \+1/);
  assert.equal(await item.locator("time").innerText(), "01:30");
  await more.click();
  await button("Повторить").click();
  await history.getByText("Все счётчики намазов сброшены").waitFor();
  assert.equal(await more.count(), 0);
  assert.equal(await history.getByRole("listitem").count(), 21);
  assert.equal(await history.getByRole("heading", { level: 3 }).count(), 2);
  assert.deepEqual(cursors, [null, "2", "2"]);
  await page.keyboard.press("Escape");
  await history.waitFor({ state: "hidden" });
  assert.equal(await input("fajr").inputValue(), "3000");
  events.length = 0;
  await button("История").click();
  await history.getByText(/первые отметки/).waitFor();
  await button("Закрыть историю").click();
  assert.equal(await input("fajr").inputValue(), "3000");
});

test("Возврат от известной суммы к оценке сохраняет паузу после родов", async t => {
  const { page, button, input } = await openCalculator(t);
  await page.locator("#maturity-date").fill("2015-01-01");
  await page.locator("#prayer-start-date").fill("2017-09-30");
  await button("+ Роды").click();
  await input("event-1-begin").fill("2015-10-08");
  await input("event-1-end").fill("2016-07-14");
  await input("event-1-nifas").fill("40");
  await input("event-1-resume").fill("2017-09-30");
  await page.locator('[value="known"]').check();
  await input("total").fill("10");
  const calculate = async () => {
    const request = page.waitForRequest("**/api/prayers/calculate/female-complex");
    await button("Рассчитать").click();
    return (await request).postDataJSON().births_data[0];
  };
  assert.equal((await calculate()).cycle_resume_date, undefined);
  await page.locator('[value="regular"]').check();
  await input("hayd").fill("5");
  await input("length").fill("28");
  assert.equal((await calculate()).cycle_resume_date, "2017-09-30");
});
