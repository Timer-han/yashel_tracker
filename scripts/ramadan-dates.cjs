// node scripts/ramadan-dates.cjs > app/core/ramadan.csv
// Inclusive fasting dates. DUM RF overrides for published local dates:
// https://dumrf.ru/common/event/23219 https://dumrf.ru/common/event/24635
// https://www.dumrf.ru/upravlenie/documents/25947
const published = {
  2024: ["2024-03-11", "2024-04-09"],
  2025: ["2025-03-01", "2025-03-29"],
  2026: ["2026-02-19", "2026-03-19"],
};
const fmt = new Intl.DateTimeFormat("en-u-ca-islamic-umalqura", { month: "numeric", timeZone: "UTC" });
const iso = d => new Date(d).toISOString().slice(0, 10);
let start;
for (let d = Date.UTC(1899, 0, 1); d < Date.UTC(2102, 0, 1); d += 86400000) {
  if (fmt.format(d) === "9") start ??= iso(d);
  else if (start) {
    const year = Number(start.slice(0, 4));
    if (year >= 1900 && year <= 2100)
      console.log(published[year] ? published[year].join(",") + ",dumrf" : [start, iso(d - 86400000), "estimate"].join(","));
    start = undefined;
  }
}
