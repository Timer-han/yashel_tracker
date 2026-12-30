import type { FastCalendar, Kaffarat, Period } from "./statistics";

export const shift = (day:string, n:number) => new Date(Date.parse(day)+n*86400000).toISOString().slice(0,10);

export function context(day:string, data:FastCalendar, periods:Period[]) {
  if(day < "1900-01-01" || day > "2100-12-31") return "blocked";
  if(data.owners?.[day] && !data.slots?.[day]) return "blocked";
  if (periods.some(([a,b]) => a<=day && day<=b)) return "ramadan";
  if (data.slots?.[day]) return data.slots[day];
  if (data.kaffarats?.some(k => !k.archived && k.attempts.some(a => a.problem && a.start<=day && day<=a.until))) return "blocked";
  return "regular";
}

export function startProblem(day:string, data:FastCalendar, periods:Period[], selected:Kaffarat, restart:boolean) {
  if(day < "1900-01-01" || day > "2100-11-02") return "calendarRange";
  const end = shift(day,59);
  if(periods.some(([a,b]) => day<=b && end>=a)) return "ramadanOverlap";
  const latest = selected.attempts.at(-1);
  if(!restart && selected.attempts.slice(0,-1).some(a => day<=a.start || a.marked.some(d=>d>=day))) return "restartDate";
  if(restart && latest && (day<=latest.start || latest.marked.some(d=>d>=day))) return "restartDate";
  if(!restart && latest?.marked.some(d => d<day || d>end)) return "outsideMarks";
  if(data.kaffarats.some(k => !k.archived && k.attempts.some(a =>
    a.id!==latest?.id && a.start<=end && day<=a.until))) return "planOverlap";
  if(Object.keys(data.days).some(d=>day<=d && d<=end && data.owners[d]!==selected.id)) return "markedOverlap";
  return null;
}
