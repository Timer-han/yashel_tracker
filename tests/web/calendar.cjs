const assert = require("node:assert/strict");
const { test } = require("node:test");
const { chromium } = require("playwright");

const origin = "http://127.0.0.1:" + (process.env.WEB_TEST_PORT || "3000");
test("Год намазов, отметки постов и каффарат на телефоне и ПК", async t => {
  const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH });
  t.after(() => browser.close());
  const page = await browser.newPage({ hasTouch:true, viewport: { width: 360, height: 800 } });
  page.setDefaultTimeout(4500);
  const errors = [];
  page.on("pageerror", e => errors.push(e.message));
  const fasting = { today: "2024-01-30", revision: "a", days: {}, owners: {}, slots: {}, kaffarats: [],
    totals: { fasting_missed_days: 10, fasting_completed_days: 0, fasting_remaining_days: 10 } };
  const prayers = Object.fromEntries([1, 6, 11, 16, 21, 26].map((n, i) => ["2024-01-0" + (i + 1), n]));
  await page.route("**/*", route => {
    const url = new URL(route.request().url());
    if (url.origin !== origin) return route.abort();
    if (!url.pathname.startsWith("/api/")) return route.continue();
    if (url.pathname === "/api/statistics/me") return route.fulfill({ json: {
      total_completed: 81, total_missed: 100, total_remaining: 19, prayers: {},
    } });
    if (url.pathname !== "/api/statistics/calendar") return route.fulfill({ json: {
      role: "user", username: "Тест", gender: "male", is_registered: true,
    } });
    if (route.request().method() === "GET") return route.fulfill({ json: { prayers, fasting, periods: [["2023-03-23", "2023-04-20", "estimate"]] } });
    const { day, action, dates, include, quantity, kaffarat_id } = route.request().postDataJSON();
    if (action === "create") {
      for (let i=0; i<quantity; i++) {
        const id = fasting.kaffarats.length+1;
        fasting.kaffarats.push({ id, number:id, archived:false, attempts:[], progress:null });
      }
    } else if (action === "start") {
      const plan = fasting.kaffarats.find(k => k.id===kaffarat_id);
      plan.progress = { id:1, start:day, first:day, end:"2024-03-29", streak:0, runs:[], marked:[] };
      plan.attempts = [plan.progress];
      fasting.slots[day] = kaffarat_id;
    }
    else dates.forEach(d => {
      if (kaffarat_id) fasting.owners[d] = kaffarat_id;
      if (action === "clear") delete fasting.days[d];
      else fasting.days[d] = action === "regular" && !include ? "recorded" :
        action === "missed" && include ? "counted" : action;
    });
    return route.fulfill({ json: fasting });
  });
  await page.goto(origin + "/ru/statistics");
  const button = name => page.getByRole("button", { name, exact: true });
  const day = page.locator('button[aria-current="date"]:visible');
  await day.waitFor();
  for (const width of [320, 390, 1280]) {
    await page.setViewportSize({ width, height: 900 });
    await page.waitForFunction(count => document.querySelectorAll("main section").length === count, width === 1280 ? 3 : 1);
    assert.equal(await page.locator('button[title^="2024-"]:not(section button):visible').count(), 366);
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    if (process.env.CALENDAR_SCREENSHOTS) await page.screenshot({path: "/tmp/ycal-" + width + ".png", fullPage:true});
  }
  const dialog = page.getByRole("dialog");
  const save = async () => {
    await dialog.getByRole("button",{name:"Сохранить"}).click();
    await dialog.waitFor({state:"hidden"});
  };
  await day.click();
  assert.ok(await dialog.getByRole("checkbox").isChecked());
  await save();
  assert.equal(fasting.days[fasting.today], "regular");
  await page.getByText("Каффараты",{exact:true}).click();
  await button("+ Добавить каффарат").click();
  await page.getByRole("spinbutton").fill("3");
  await button("Добавить").click();
  await page.getByRole("button", { name: /^Каффарат №3/ }).waitFor();
  const old = page.locator('section button[aria-label^="2024-01-29"]');
  await old.click();
  assert.equal(await dialog.getByRole("checkbox").isChecked(), false);
  assert.equal(await button("Пропуск в Рамадан").count(),0);
  assert.equal(await button("День каффарата пропущен").count(),0);
  await button("Отмена").click();
  await button("Выбрать дату начала").click();
  await page.locator('button[aria-expanded]').filter({hasText:/2024/}).click();
  const pickerDays = page.getByRole("group",{name:"Начало поста"});
  assert.equal(await pickerDays.getByRole("button",{name:/29 янв/}).getAttribute("aria-disabled"),"true");
  await pickerDays.getByRole("button",{name:"Следующий месяц"}).click();
  await pickerDays.getByRole("button",{name:/^1 фев/}).click();
  await button("Выделить 60 дней").click();
  await button("Исправить дату начала").waitFor();
  assert.equal(fasting.kaffarats[0].progress.start,"2024-02-01");
  await button("Удалить каффарат").click();
  await dialog.getByRole("button",{name:"Отмена"}).click();
  assert.equal(fasting.kaffarats.length,3);
  await page.setViewportSize({width:320,height:800});
  const picker = page.getByRole("combobox");
  await picker.fill("март 2023");
  await picker.press("Enter");
  await button("Выбрать несколько дней").click();
  const cell = d => page.locator('section button[data-fast-day="'+d+'"]');
  await cell("2023-03-29").click();
  await cell("2023-03-23").click();
  await button("Отметить · 7").waitFor();
  await cell("2023-03-25").click();
  await button("Отметить · 6").waitFor();
  await button("Отменить выбор").click();
  await button("Выбрать несколько дней").click();
  const point=async d=>{const box=await cell(d).boundingBox();return [box.x+box.width/2,box.y+box.height/2];};
  await cell("2023-03-23").evaluate(el=>el.scrollIntoView({block:"center"}));
  await page.mouse.move(...await point("2023-03-23"));
  await page.mouse.down();
  await page.mouse.move(...await point("2023-03-31"),{steps:6});
  await page.mouse.up();
  await button("Отметить · 9").waitFor();
  await button("Отменить выбор").click();
  await button("Выбрать несколько дней").click();
  await cell("2023-03-31").evaluate(el=>el.scrollIntoView({block:"center"}));
  const touch = await page.context().newCDPSession(page);
  async function swipe(type,day){
    const [x,y]=day ? await point(day) : [];
    await touch.send("Input.dispatchTouchEvent",{type,touchPoints:day?[{x,y}]:[]});
  }
  await swipe("touchStart","2023-03-31");
  await swipe("touchMove","2023-03-24");
  await swipe("touchEnd");
  await button("Отметить · 8").waitFor();
  await button("Отменить выбор").click();
  await button("Выбрать несколько дней").click();
  await cell("2023-03-30").click();
  await button("Следующий месяц").click();
  await cell("2023-04-04").click();
  await button("Отметить · 6").waitFor();
  await button("Предыдущий месяц").click();
  await button("Отменить выбор").click();
  await button("Выбрать несколько дней").click();
  await page.getByText("Все дни Рамадана без отметок · 29").click();
  await page.locator('section button[aria-label^="2023-03-23"]').click();
  await button("Отметить · 28").click();
  await button("Пропуск в Рамадан").click();
  assert.equal(await dialog.getByRole("checkbox").isChecked(), false);
  await save();
  assert.equal(fasting.days["2023-04-20"], "missed");
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  await page.locator('section button[aria-label^="2023-03-23"]').click();
  assert.equal(await button("Восполненный пост").count(),0);
  assert.equal(await button("Пост в Рамадан соблюдён").getAttribute("aria-pressed"),"true");
  await save();
  assert.equal(fasting.days["2023-03-23"], "observed");
  assert.deepEqual(errors, []);
});

test("Сегодня на главной можно отметить Рамадан или каффарат и отменить отметку", async t => {
  const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH });
  t.after(() => browser.close());
  const page = await browser.newPage({ viewport: { width: 320, height: 740 } });
  page.setDefaultTimeout(4500);
  const totals = { fasting_missed_days: 2, fasting_completed_days: 0, fasting_remaining_days: 2 };
  const fasting = { today:"2026-03-19", revision:"0", days:{}, owners:{}, slots:{}, kaffarats:[], totals };
  const actions = [];
  await page.route("**/api/**",route=>{
    const path = new URL(route.request().url()).pathname;
    if(path==="/api/prayers") return route.fulfill({json:[]});
    if(path==="/api/fasting") return route.fulfill({json:totals});
    if(path==="/api/statistics/fasting-calendar") return route.fulfill({json:{fasting,periods:[["2026-02-19","2026-03-19","dumrf"]]}});
    if(path==="/api/statistics/calendar"){
      const body=route.request().postDataJSON();
      actions.push(body);
      fasting.revision=String(actions.length);
      if(body.action==="clear") delete fasting.days[fasting.today];
      else fasting.days[fasting.today]=body.action;
      return route.fulfill({json:fasting});
    }
    return route.fulfill({json:{role:"user",username:"Тест",gender:"male",is_registered:true}});
  });
  const button = name => page.getByRole("button",{name,exact:true});
  for(const [label,action,miss] of [["Сегодня · Отметить пост Рамадана","observed","missed"],["Сегодня · Отметить каффарат №3","kaffarat","skip"]]){
    await page.goto(origin+"/ru/dashboard");
    await button(label).click();
    await button("Отменить отметку").click();
    await button(label).waitFor();
    assert.equal(actions.at(-2).action,action);
    assert.equal(actions.at(-1).action,"clear");
    page.once("dialog", d=>d.accept());
    await button("Пропуск").click();
    await button("Отменить отметку").click();
    await button(label).waitFor();
    assert.equal(actions.at(-2).action,miss);
    assert.equal(actions.at(-2).kaffarat_id,fasting.slots[fasting.today]);
    assert.deepEqual(actions.at(-2).dates,[fasting.today]);
    assert.equal(actions.at(-1).action,"clear");
    fasting.today="2026-11-04";
    fasting.slots[fasting.today]=42;
    fasting.kaffarats=[{id:42,number:3,attempts:[]}];
  }
});
