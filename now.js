// now.js — zakładka „Levele” (NQ Predict) i komentarz na żywo „Co się teraz dzieje”.
// Dane: D.teraz (komentarz) i D.lv2 (boxy) z now_live.py. Podpina się pod render() z index.html.
(function(){
const css=`
.tabs{display:flex;gap:4px;background:var(--card);border:1px solid var(--line);border-radius:999px;padding:4px}
.tabs button{border:0;background:transparent;color:var(--mut);font:600 13.5px var(--sf);padding:0 18px;min-height:36px;border-radius:999px;cursor:pointer}
.tabs button[aria-selected=true]{background:var(--tx);color:var(--bg)}
.tabs button:focus-visible,.nb a:focus-visible{outline:2px solid var(--acc);outline-offset:2px}
[data-view=lev] .g:not(#levg),[data-view=lev] .mkt{display:none}[data-view=bias] #levg{display:none}
#levg{align-items:stretch}
.nb{grid-column:span 12;display:grid;grid-template-columns:minmax(0,1.25fr) minmax(0,1fr);gap:8px 36px}
.nb h3{font:600 27px/1.15 var(--sf);letter-spacing:-.025em;margin:10px 0 8px;text-wrap:balance}
.nb p{margin:0 0 8px;color:#c9cdd4;max-width:68ch}.nb .t b{color:var(--tx);font-weight:600}
.nl{list-style:none;margin:6px 0 0;padding:0}.nl li{padding:8px 0;border-top:1px solid var(--line);color:#c9cdd4;font-size:14.5px}.nl li:first-child{border-top:0}
.nl time{font:500 12.5px var(--mf);color:var(--mut);margin-right:10px}
.sig{display:inline-block;font:600 13px var(--sf);padding:5px 12px;border-radius:999px;background:var(--card2);color:var(--mut);margin:2px 0 8px}
.sig.uw{background:var(--neubg);color:#facc15}.sig.up{background:var(--bullbg);color:#4ade80}.sig.dn{background:var(--bearbg);color:#fb7185}
#lvch{grid-column:span 8;padding:18px 18px 12px}#lvch svg{display:block;width:100%;height:440px;margin-top:8px}
#lvbest{grid-column:span 4;display:flex;flex-direction:column}
.t+.bx{margin-top:12px}.bx{padding:12px 0;border-top:1px solid var(--line)}.bx .r1{display:flex;justify-content:space-between;gap:12px;align-items:baseline}
.bx .pr1{font:600 17px var(--mf)}.bx .pc{font:600 21px var(--sf);letter-spacing:-.02em}.bx .src{font-size:13px;color:var(--mut);margin-top:2px}
.bx .bar{margin-top:7px;height:6px}.bx.top .pc{color:var(--acc)}.bx.top .bar span{background:var(--acc)}
#lvhow{grid-column:span 6;align-self:start}#lvst{grid-column:span 6}#lvst table{margin-top:4px}#lvst td:not(:first-child),#lvst th:not(:first-child){text-align:right;font-variant-numeric:tabular-nums}
@media(max-width:1100px){.nb{grid-template-columns:minmax(0,1fr)}#lvch,#lvbest,#lvhow,#lvst{grid-column:span 12}}
@media(max-width:620px){#lvch svg{height:340px}.nb h3{font-size:23px}#lvst th,#lvst td{padding:8px 5px;font-size:12.5px}}`;
const st=document.createElement("style");st.textContent=css;document.head.appendChild(st);
const $=i=>document.getElementById(i), wrap=document.querySelector(".wrap"), g=document.querySelector(".g");
const pl=t=>{const d=Date.parse(t);return isNaN(d)?"":fmt(d,TZ_PL);}, P=x=>Math.round(x*100)+"%", n0=x=>num(x,2);
const tabs=document.createElement("div");tabs.className="tabs";tabs.setAttribute("role","tablist");
tabs.innerHTML='<button role="tab" id="tB">Bias</button><button role="tab" id="tL">Levele</button><button role="tab" id="tT">Trade’y</button>';
document.querySelector(".nav .logo").after(tabs);
const nb=document.createElement("div");nb.className="c nb";nb.id="nowc";nb.setAttribute("aria-live","polite");$("ring").after(nb);
const sb=document.createElement("div");sb.className="c nb";sb.id="scenc";sb.hidden=true;nb.after(sb);
const pc=document.createElement("div");pc.className="c nb";pc.id="planc";pc.hidden=true;$("ring").after(pc);
const rysPlan=()=>{const h=planBlock(D&&D.plan);pc.hidden=!h;pc.innerHTML=h;};
const rysScen=()=>{rysPlan();const h=scenBlock(D&&D.scen);sb.hidden=!h;sb.innerHTML=h;};
const L=document.createElement("div");L.className="g";L.id="levg";
L.innerHTML='<div class="c nb" id="nowl"></div><div class="c" id="lvch"></div><div class="c" id="lvbest"></div><div class="c" id="lvhow"></div><div class="c" id="lvst"></div>';
g.after(L);
function view(v){document.body.dataset.view=v;$("tB").setAttribute("aria-selected",v==="bias");$("tL").setAttribute("aria-selected",v==="lev");$("tT").setAttribute("aria-selected",v==="tr");if(v==="lev")draw();dispatchEvent(new Event("widok"));}
const route=()=>view(location.hash==="#levele"?"lev":location.hash==="#trade"?"tr":"bias");
$("tB").onclick=()=>{history.replaceState(null,"","#bias");route();};$("tL").onclick=()=>{history.replaceState(null,"","#levele");route();};$("tT").onclick=()=>{history.replaceState(null,"","#trade");route();};
addEventListener("hashchange",route);
// plan dnia (D.plan z plan_dnia.py): co może paść najpierw i jak duży będzie ruch; nigdy kierunek
function planBlock(R){
  if(!R||R.date!==D.date) return "";
  const h='<div style="grid-column:1/-1"><div class="t">Plan dnia</div></div>', stop='<p class="t" style="grid-column:1/-1;margin:8px 0 0">To cele i wielkość ruchu, a nie kierunek dnia. Szansę na wzrost pokazuje bias.</p>';
  if(R.krotki) return h+'<p style="grid-column:1/-1">Dziś skrócona sesja w USA. Szanse sprawdziliśmy tylko na pełnych dniach, więc planu nie podaję.</p>';
  const C=R.cel, swiezy=C&&(Date.now()-Date.parse(R.asof))<25*60000;
  const rz=(a,b,p)=>`<div class="bx"><div class="r1"><span>${a}</span><span class="pc">${P(p)}</span></div><div class="bar"><span style="width:${P(p)}"></span></div>${b?`<div class="src">${b}</div>`:""}</div>`;
  let L=`<div class="t" style="margin-top:10px">Co może paść pierwsze (do 23:00)</div>`;
  if(swiezy){
    const g=C.gora,d=C.dol,a=g.p>=d.p?g:d,z=Math.max(g.p,d.p),big=C.zaden>z?"Raczej żaden":Math.abs(g.p-d.p)<.1?"Nierozstrzygnięte":a.nazwa[0].toUpperCase()+a.nazwa.slice(1);
    L+=`<h3>${esc(big)}</h3>`+rz(`<b class="pr1">${n0(g.lvl)}</b> ${esc(g.nazwa)}`,g.pkt?`${g.pkt} pkt nad ceną`:"przy cenie",g.p)+rz(`<b class="pr1">${n0(d.lvl)}</b> ${esc(d.nazwa)}`,d.pkt?`${d.pkt} pkt pod ceną`:"przy cenie",d.p)+rz("Żaden z nich","",C.zaden)+
      `<p class="t" style="margin-top:10px">${a.pkt<25&&C.zaden<z?"Ten level leży tuż obok ceny, więc to mało mówi. ":""}Szansa wynika głównie z odległości: bliższy level zwykle pada pierwszy.${(C.zebrane||[]).length?` Dziś już zebrane: ${esc(C.zebrane.join(" i "))}.`:""}</p>`;
    if(C.hod) L+=`<div class="t" style="margin-top:14px">Czy high i low dnia już są</div>${li([["High",C.hod],["Low",C.lod]].map(([n,x])=>`<li>${n} dnia ${n0(x.lvl)} z ${pl(x.t)}: <b style="color:var(--tx)">${P(x.p)}</b> szans, że już zostanie</li>`))}`;
  } else L+=`<p style="margin-top:8px">${["stare","brak"].includes((D.dane||{}).stan)?"Czekam na świeże świece.":"Cel podaję od 00:00 do 19:00. Później dzień jest już w większości zrobiony."}</p>`;
  const S=D.sessions.filter(s=>(R.ses||{})[s.id]&&stat(s)!=="done").map(s=>{const w=R.ses[s.id],k=w.kons>=w.duzy,c=w.txt==="bez wskazówki"?"":w.duzy>w.kons?"up":"uw";
    return `<div class="bx"><div class="r1"><b style="color:var(--tx)">${esc(s.name)}</b><span class="sig" style="margin:0;${c==="up"?"color:#a5b4fc":""}">${esc(w.txt)}</span></div>
      <div class="src">konsolidacja ${P(w.kons)} · duży ruch ${P(w.duzy)}${w.wczesny?" · wstępnie":""}${w.test?" · w testach":""}</div>${(w.powody||[]).map(x=>`<div class="src">${esc(x.txt[0].toUpperCase()+x.txt.slice(1))}: ${k?"konsolidacja":"duży ruch"} w ${P(x.p)} takich dni, zwykle ${P(x.baza)}</div>`).join("")}</div>`;}).join("");
  const W=S?`<div class="t" style="margin-top:10px">Jak duży będzie ruch</div>${S}<p class="t" style="margin-top:10px">Konsolidacja to mały zasięg: dolne 30% z 60 ostatnich takich sesji. Duży ruch to górne 30%.</p>`:"";
  const F=R.fomc?'<p style="grid-column:1/-1"><b style="color:var(--tx)">Dziś decyzja Fed.</b> W takie dni NY AM zwykle jest spokojne (26 z 37), a NY PM ma duży ruch (33 z 37).</p>':"";
  const z=R.swieca, g9=z&&pl(new Date(Date.parse(z.t)-36e5).toISOString()), g10=z&&pl(z.t), g16=z&&pl(new Date(Date.parse(z.t)+216e5).toISOString()), kr=z&&(z.up?"w górę":"w dół");
  const Z=!z||Date.now()>Date.parse(z.t)+216e5?"":`<div style="grid-column:1/-1;margin-top:8px;padding:14px 16px;border-radius:14px;background:var(--card2)">`+(Date.now()<Date.parse(z.wazne_do)
    ?`<b style="color:${z.up?"#4ade80":"#fb7185"}">Mocna świeca ${g9}–${g10} ${kr}</b><p style="margin:4px 0 0">W takie dni o ${g16} NQ było ${z.up?"wyżej":"niżej"} niż o ${g10} (${n0(z.cena)}) w ok. ${P(z.p)} przypadków, a zwykle w ${P(z.baza)}. To mała przewaga, nie sygnał wejścia.</p>`
    :`<b style="color:var(--tx)">Świeca ${g9}–${g10} wskazała ${kr}</b><p style="margin:4px 0 0">Od tamtej chwili (${n0(z.cena)}) NQ jest ${Math.abs(z.teraz)} pkt ${z.teraz>=0?"wyżej":"niżej"}. Procent dotyczył tylko godziny ${g10}, więc go już nie podaję.</p>`)+"</div>";
  return h+F+Z+`<div>${L}</div><div>${W}</div>`+stop;
}
// scenariusz (D.scen z scenario_live.py); wiek liczymy tutaj jeszcze raz, bo karta bywa otwarta długo
function scenBlock(C){
  if(!C||!C.pola) return "";
  const p=C.pola, w=C.wiek||{}, po=C.wazne_do&&Date.now()>Date.parse(C.wazne_do), st=po?"historyczne":w.stan;
  const cls=st==="aktualne"?"up":st==="niepotwierdzone"?"uw":"dn", old=Math.round((Date.now()-Date.parse(C.asof))/60000);
  const tx=po?`Świece do ${pl(C.asof)}, sprzed ${old>180?Math.round(old/60)+" h":old+" min"}. Scenariusze ukryte, czekam na nowe dane.`:w.txt;
  const f=(t,v)=>v?`<div class="t" style="margin-top:14px">${t}</div><p>${esc(v)}</p>`:"";
  const h=`<div style="grid-column:1/-1"><span class="sig ${cls}">Dane ${esc(st)}</span> <span class="t">${esc(tx||"")}</span></div>`;
  if(po||st==="historyczne") return h+`<div>${f("Co już się stało",p.stalo)}</div><div>${po?"":f("Na co czekamy",p.czekamy)}</div>`;
  const lv=(p.plynnosc||[]).length?`<div class="t" style="margin-top:14px">Płynność ważna dla tej sesji</div>${li(p.plynnosc.map(x=>`<li>${esc(x.txt)}</li>`))}`:"";
  return h+`<div>${f("Bias"+(C.aktualny===false?" · nieaktualny":""),p.bias)}${f("Dlaczego",p.dlaczego)}${f("Co już się stało",p.stalo)}${lv}</div>
    <div>${f("Na co czekamy",p.czekamy)}${f("Scenariusz wzrostowy",p.wzrost)}${f("Scenariusz spadkowy",p.spadek)}${f("Co unieważnia bias",p.uniewaznia)}${f("Co obserwować dalej",p.obserwuj)}<p class="t">${esc(C.przewaga||"")}</p></div>`;
}
const li=a=>`<ul class="nl">${a.join("")}</ul>`;
function nowBlock(T,short){
  if(!T) return '<div><div class="t">Co się teraz dzieje</div><p style="margin-top:10px">Komentarz pojawi się po najbliższym przeliczeniu.</p></div>';
  const old=Math.round((Date.now()-Date.parse(T.asof))/60000), m={...(T.manip||{})};
  const kon=T.ses_koniec&&Date.now()>=Date.parse(T.ses_koniec), bl=!T.brak_swiec&&old>40&&(T.szukaj||[]).length;
  if(bl) T={...T,head:"Komentarz jest nieaktualny",czemu:[`Ostatni opis jest ze świec do ${pl(T.asof)}. Scenariuszy ze starych danych nie pokazuję.`],szukaj:[]},m.label="Bez oceny",m.cls="",m.text="";
  else if(kon) T={...T,szukaj:(T.szukaj||[]).filter(x=>!x.startsWith("Bias sesji "))};   // sesja się skończyła, jej bias już nic nie znaczy
  const left=`<div style="grid-column:1/-1"><div class="t">Co się teraz dzieje · świece do <b>${pl(T.asof)}</b>${old>25?` (sprzed ${old>180?Math.round(old/60)+" h":old+" min"})`:""}</div>
    <h3>${esc(T.head)}</h3>${(T.czemu||[]).map(x=>`<p>${esc(x)}</p>`).join("")}<div class="t" style="margin-top:16px">Czy to manipulacja?</div><div style="margin-top:8px"><span class="sig ${esc(m.cls||"")}">${esc(m.label||"Bez sygnału")}</span></div><p>${esc(m.text||"")}</p></div>`;
  const log=!short&&(T.log||[]).length?`<div style="grid-column:1/-1"><div class="t">Przebieg dnia</div>${li(T.log.slice(-6).reverse().map(e=>`<li><time>${pl(e.t)}</time>${esc(e.txt)}</li>`))}${T.log.length>6?`<details><summary>Wcześniej (${T.log.length-6})</summary>${li(T.log.slice(0,-6).reverse().map(e=>`<li><time>${pl(e.t)}</time>${esc(e.txt)}</li>`))}</details>`:""}</div>`:"";
  return left+log;
}
function draw(){
  const V=D&&D.lv2, el=$("lvch"); if(!V||!V.k||!V.k.length){el.innerHTML='<div class="t">Levele przed ceną</div><div class="empty">Levele pojawią się po najbliższym przeliczeniu.</div>';return;}
  el.innerHTML=`<div class="row sp"><span class="t">NQ 5m · boxy przed ceną</span><span class="t">${V.em?`expected move ±${Math.round(V.em)} pkt`:""}</span></div><svg role="img" aria-label="Wykres NQ z levelami"></svg>`;
  const sv=el.querySelector("svg"),W=sv.clientWidth||700,H=sv.clientHeight||440,R=W<520?124:150,k=V.k.slice(W<520?-48:-90),bx=V.boxes||[];
  const all=[...k.flatMap(b=>[b[1],b[2]]),...bx.flatMap(b=>[b.lo,b.hi])];let lo=Math.min(...all),hi=Math.max(...all);const pad=(hi-lo)*.05+3;lo-=pad;hi+=pad;
  const y=v=>(hi-v)/(hi-lo)*(H-22)+4,s=(W-R)/k.length,x=i=>(i+.5)*s,best=[...bx].sort((a,b)=>b.p-a.p)[0];let o="";
  for(const [v,n] of [[V.em_hi,"+EM"],[V.em_lo,"−EM"],[V.o0,"open 0:00 NY"],[V.o18,"open 18:00 NY"]]) if(v>lo&&v<hi) o+=`<line x1="0" x2="${W-R}" y1="${y(v)}" y2="${y(v)}" stroke="#3a3f49" stroke-dasharray="4 5"/><text x="4" y="${y(v)-4}" fill="#8b919c" font-size="11">${n}</text>`;
  for(const t of V.touched||[]){const i=k.findIndex(b=>b[4]===t.t);if(i>=0)o+=`<rect x="${x(i)-4*s}" y="${y(t.mid+t.h/2)}" width="${8*s}" height="${Math.max(3,y(t.mid-t.h/2)-y(t.mid+t.h/2))}" fill="#fff" opacity=".16" rx="2"/>`;}
  k.forEach((b,i)=>{const u=b[3]>=b[0],c=u?"#22c55e":"#f43f5e",a=y(Math.max(b[0],b[3]));o+=`<line x1="${x(i)}" x2="${x(i)}" y1="${y(b[1])}" y2="${y(b[2])}" stroke="${c}"/><rect x="${x(i)-s*.34}" y="${a}" width="${Math.max(1,s*.68)}" height="${Math.max(1,Math.abs(y(b[0])-y(b[3])))}" fill="${c}"/>`;});
  o+='<defs><linearGradient id="bg1" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".08"/><stop offset=".5" stop-color="#fff" stop-opacity=".62"/><stop offset="1" stop-color="#fff" stop-opacity=".08"/></linearGradient></defs>';
  const pos=bx.map(b=>({b,ty:y(b.mid)})).sort((a,b)=>a.ty-b.ty);for(let i=1;i<pos.length;i++)if(pos[i].ty-pos[i-1].ty<17)pos[i].ty=pos[i-1].ty+17;
  for(const {b,ty} of pos){const h=Math.max(8,y(b.lo)-y(b.hi));o+=`<rect x="${W-R+6}" y="${y(b.mid)-h/2}" width="${W<520?24:38}" height="${h}" fill="url(#bg1)"/><text x="${W-R+(W<520?36:50)}" y="${ty+4}" fill="${b===best?"#a5b4fc":"#f3f4f6"}" font-size="12.5" font-weight="${b===best?600:500}">${W<520?Math.round(b.mid):n0(b.mid)} · ${P(b.p)}</text>`;}
  const c=V.px;o+=`<line x1="0" x2="${W-R}" y1="${y(c)}" y2="${y(c)}" stroke="#f3f4f6" stroke-dasharray="2 3" opacity=".7"/>`;
  const step=Math.ceil(k.length/(W<520?4:7));k.forEach((b,i)=>{if(i%step===0)o+=`<text x="${x(i)}" y="${H-4}" fill="#5f6570" font-size="11">${pl(b[4])}</text>`;});
  sv.setAttribute("viewBox",`0 0 ${W} ${H}`);sv.innerHTML=o;
}
function lev(){
  const V=D.lv2;$("nowl").innerHTML=nowBlock(D.teraz,1);
  if(!V){$("lvbest").innerHTML='<div class="t">Największa szansa</div><div class="empty">Brak danych</div>';$("lvhow").hidden=$("lvst").hidden=true;return;}
  const B=[...(V.boxes||[])].sort((a,b)=>b.p-a.p);
  $("lvbest").innerHTML=`<div class="t">Największa szansa, że cena tam dojdzie do ${esc(V.do||"22:00")}</div>`+(B.length?B.map((b,i)=>`<div class="bx ${i?"":"top"}"><div class="r1"><span class="pr1">${n0(b.mid)}</span><span class="pc">${P(b.p)}</span></div><div class="bar"><span style="width:${P(b.p)}"></span></div>
    <div class="src">${b.side==="up"?"nad ceną":"pod ceną"}, ${Math.round(Math.abs(b.mid-V.px))} pkt${b.p1h!=null?` · w godzinę ${P(b.p1h)}`:""}<br>${esc((b.zrodla||[]).join(", "))}</div></div>`).join(""):`<div class="empty">${esc(V.pusto||"Teraz żaden level nie ma co najmniej 60% szans.")}</div>`)+(V.pierwszy?`<p class="t" style="margin:auto 0 0;padding-top:14px;border-top:1px solid var(--line)">${esc(V.pierwszy)}</p>`:"");
  $("lvhow").innerHTML=`<div class="t">Jak to czytać</div>${li((V.jak||[]).map(x=>`<li>${esc(x)}</li>`))}`;
  const T=V.tab&&V.tab.kol&&V.tab.w?V.tab:null;$("lvst").innerHTML=T?`<div class="t">${esc(T.tytul)}</div><table><thead><tr>${T.kol.map(c=>`<th>${esc(c)}</th>`).join("")}</tr></thead><tbody>${T.w.map(r=>`<tr>${r.map(c=>`<td>${esc(c)}</td>`).join("")}</tr>`).join("")}</tbody></table><p class="t" style="margin:10px 0 0">${esc(T.opis||"")}</p>`:"";
  $("lvst").hidden=!T;draw();
}
const base=window.render;
window.render=function(){base();if(!D)return;$("nowc").innerHTML=nowBlock(D.teraz);rysScen();lev();};
let w0=0;new ResizeObserver(()=>{const w=wrap.clientWidth;if(w!==w0){w0=w;if(D&&document.body.dataset.view==="lev")draw();}}).observe(wrap);
setInterval(()=>{if(D){$("nowc").innerHTML=nowBlock(D.teraz);rysScen();$("nowl").innerHTML=nowBlock(D.teraz,1);}},60000);
route();if(D)window.render();
})();
