import { useRef, useState, type PointerEvent } from "react";
import { shift } from "@/lib/calendar-rules";

type Gesture = { id:number; start:string; last:string; base:string[]; moved:boolean };

export function useDayRange(selection:string[], change:(dates:string[])=>void,
  category:(day:string)=>string|number, today:string) {
  const pointer = useRef<Gesture|null>(null);
  const suppressClick = useRef(false);
  const [warning,setWarning] = useState(false);

  function span(base:string[],start:string,end:string,remove:boolean) {
    const next = new Set(base);
    const kind = category(start);
    const direction = start<=end ? 1 : -1;
    let d = start;
    for(let i=0;i<60;i++) {
      if(d>today || category(d)!==kind || kind==="blocked") break;
      if(remove) next.delete(d);
      else if(next.size<60) next.add(d);
      else if(!next.has(d)) break;
      if(d===end) {
        setWarning(false);
        change([...next].sort());
        return;
      }
      d=shift(d,direction);
    }
    setWarning(true);
    change(base);
  }

  function tap(day:string,detail:number,individual:boolean) {
    if(detail && suppressClick.current) return;
    setWarning(false);
    if(selection.length===1 && selection[0]!==day && !individual) {
      span(selection,selection[0],day,false);
    } else change(selection.includes(day) ? selection.filter(d=>d!==day) : [...selection,day].sort());
  }

  function down(e:PointerEvent<HTMLButtonElement>,day:string) {
    if(!e.isPrimary || e.button!==0) return;
    suppressClick.current=false;
    e.currentTarget.setPointerCapture(e.pointerId);
    pointer.current={id:e.pointerId,start:day,last:day,base:selection,moved:false};
  }
  function move(e:PointerEvent<HTMLButtonElement>) {
    const drag=pointer.current;
    if(!drag || drag.id!==e.pointerId) return;
    const day=document.elementFromPoint(e.clientX,e.clientY)?.closest<HTMLElement>("[data-fast-day]")?.dataset.fastDay;
    if(!day || day===drag.last) return;
    drag.last=day;
    drag.moved=true;
    span(drag.base,drag.start,day,drag.base.includes(drag.start));
  }
  function finish(e:PointerEvent<HTMLButtonElement>) {
    const drag=pointer.current;
    if(!drag || drag.id!==e.pointerId) return;
    if(e.type==="pointercancel" || e.type==="lostpointercapture") change(drag.base);
    suppressClick.current=drag.moved;
    pointer.current=null;
  }
  return {down,move,finish,tap,warning,reset:()=>setWarning(false)};
}
