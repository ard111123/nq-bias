// trades.js — zakładka „Trade'y”: dziennik właściciela strony, widoczny dla wszystkich.
// Każdy trade to jedno zgłoszenie (issue) w repo, założone przez właściciela. Strona tylko czyta, bez kluczy.
(function(){
const OWNER="ard111123", REPO=OWNER+"/nq-bias", GH="https://github.com/"+REPO, KEY="nqtr1";
const URLA=`https://api.github.com/repos/${REPO}/issues?creator=${OWNER}&state=open&per_page=100&page=`;
const SES=["Azja","Londyn","NY AM","NY PM"];
const css=`
[data-view=tr] .g:not(#trg),[data-view=tr] .mkt,[data-view=tr] #mban,[data-view=tr] #dban{display:none}body:not([data-view=tr]) #trg{display:none}
#trg>.c{grid-column:span 12}#trg #trsum{grid-column:span 5}#trg #trcv{grid-column:span 7;display:flex;flex-direction:column}
#trsum .big{font:600 46px/1.05 var(--sf);letter-spacing:-.035em;margin:10px 0 4px;font-variant-numeric:tabular-nums}
.trk{display:grid;grid-template-columns:1fr 1fr;gap:0 24px;margin-top:14px}.trk div{display:flex;justify-content:space-between;gap:10px;padding:9px 0;border-top:1px solid var(--line);font-size:14px;color:var(--mut)}
.trk b{color:var(--tx);font-weight:600;font-variant-numeric:tabular-nums;white-space:nowrap}
#trcv svg{display:block;width:100%;height:230px;margin-top:10px;flex:1}
.zy{color:#4ade80!important}.st{color:#fb7185!important}
.trn{color:var(--mut);font-size:13.5px;margin:12px 0 0;max-width:70ch}
.tr1{padding:16px 0;border-top:1px solid var(--line)}.tr1 .gr{display:flex;justify-content:space-between;gap:14px;align-items:baseline}
.tr1 .kt{font-size:14px;color:var(--mut)}.tr1 .kt b{color:var(--tx);font-weight:600}.tr1 .pn{font:600 19px var(--sf);letter-spacing:-.02em;font-variant-numeric:tabular-nums;white-space:nowrap}
.tr1 p{margin:6px 0 0;color:#c9cdd4;max-width:75ch;white-space:pre-line;overflow-wrap:anywhere}
.tr1 a,.trn a{color:var(--acc);font-size:13px}.tr1 a{display:table;margin-top:6px}.tr1 img{display:block;max-width:min(100%,560px);max-height:360px;border-radius:14px;border:1px solid var(--line);margin-top:10px}
.trb{border:0;border-radius:999px;background:var(--tx);color:var(--bg);font:600 14px var(--sf);padding:0 20px;min-height:42px;cursor:pointer}
.trb.dr{background:var(--card2);color:var(--tx)}.trb:focus-visible,#trf :focus-visible{outline:2px solid var(--acc);outline-offset:2px}
#trf{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:14px;margin-top:16px}#trf[hidden]{display:none}
#trf label{display:block;font:500 13px var(--sf);color:var(--mut);min-width:0}#trf .sz{grid-column:1/-1}
#trf input,#trf select,#trf textarea{display:block;width:100%;margin-top:6px;min-height:44px;padding:10px 12px;border-radius:12px;border:1px solid var(--line2);background:var(--card2);color:var(--tx);font:16px var(--sf);color-scheme:dark}
#trf textarea{min-height:96px;resize:vertical}#trerr{color:#fb7185;font-size:14px;margin:0}#trerr:empty{display:none}
@media(max-width:1100px){#trg #trsum,#trg #trcv{grid-column:span 12}}
@media(max-width:620px){#trf{grid-template-columns:1fr 1fr}.trk{grid-template-columns:1fr}.tabs button{padding:0 14px}#trsum .big{font-size:38px}}`;
const st=document.createElement("style");st.textContent=css;document.head.appendChild(st);
const $=i=>document.getElementById(i);
const G=document.createElement("div");G.className="g";G.id="trg";
G.innerHTML=`<div class="c" id="trsum"></div><div class="c" id="trcv"></div>
<div class="c"><div class="row sp wr"><span class="t">Nowy trade</span><button class="trb" id="trop" aria-expanded="false" aria-controls="trf">Dodaj trade</button></div>
<form id="trf" hidden novalidate>
<label>Data<input type="date" id="fd" required></label><label>Kierunek<select id="fk"><option>Long</option><option>Short</option></select></label>
<label>PnL w $<input id="fp" inputmode="text" placeholder="250 albo -120" autocomplete="off"></label><label>Punkty (opcjonalnie)<input id="fu" inputmode="text" placeholder="np. 25" autocomplete="off"></label>
<label>Sesja<select id="fs">${SES.map(s=>`<option>${s}</option>`).join("")}</select></label>
<label class="sz">Opis<textarea id="fo" maxlength="1500" placeholder="Czemu wszedłeś, co zadziałało, co poprawić"></textarea></label>
<p id="trerr" class="sz" role="alert"></p>
<div class="sz"><button class="trb">Dalej na GitHub</button><p class="trn">Otworzy się GitHub z gotowym wpisem. Kliknij tam zielony przycisk, żeby go zapisać. Zrzut z wykresu możesz tam przeciągnąć do treści. Dodawać może tylko właściciel strony, a wpisy są publiczne.</p></div></form></div>
<div class="c"><div class="row sp wr"><span class="t">Wszystkie trade’y</span><button class="trb dr" id="trod">Odśwież</button></div><div id="trl"></div></div>`;
document.querySelector(".g").after(G);

const liczba=s=>{s=String(s??"").replace(/[\s\u00a0$]|usd|pkt/gi,"").replace(/[−–]/g,"-");
  if(!/^[+-]?\d{1,9}([.,]\d{1,2})?$/.test(s)) return null;return Number(s.replace(",","."));};
const dataOk=s=>/^20\d\d-\d\d-\d\d$/.test(s)&&!isNaN(Date.parse(s+"T12:00:00Z"))&&new Date(s+"T12:00:00Z").toISOString().slice(0,10)===s;
const dzis=()=>new Intl.DateTimeFormat("sv-SE",{timeZone:TZ_PL}).format(new Date());
const kw=(v,z)=>{const a=Math.abs(v),t=a.toLocaleString("pl-PL",{minimumFractionDigits:a%1?2:0,maximumFractionDigits:2,useGrouping:"always"});return (v<0?"−":z&&v>0?"+":"")+t+" $";};
const kl=v=>v>0?"zy":v<0?"st":"";

function czytaj(i){
  if(!i||i.pull_request||!/^trade\b/i.test(i.title||"")||String(i.user&&i.user.login).toLowerCase()!==OWNER) return null;
  const n=Number(i.number), url=GH+"/issues/"+n, b=String(i.body||"").replace(/\r/g,"");
  const m=b.match(/^\s*Opis:[ \t]*/im), gl=m?b.slice(0,m.index):b;
  let op=m?b.slice(m.index+m[0].length):"";
  const pole=k=>{const x=gl.match(new RegExp("^\\s*"+k+":[ \\t]*(.*)$","im"));return x?x[1].trim():"";};
  const img=[...b.matchAll(/https:\/\/github\.com\/user-attachments\/assets\/[0-9a-f-]{36}/gi)].map(x=>x[0]);
  op=op.replace(/!\[[^\]]*\]\([^)]*\)/g,"").replace(/<img\b[^>]*>/gi,"").replace(/\n{3,}/g,"\n\n").trim();
  const d=pole("Data"),p=liczba(pole("PnL")),k=pole("Kierunek").toLowerCase(),s=pole("Sesja");
  if(!dataOk(d)||p===null||!/^(long|short)$/.test(k)) return {zly:1,n,url};
  return {n,url,d,p,k:k==="long"?"Long":"Short",u:liczba(pole("Punkty")),s:SES.includes(s)?s:"",op,img:[...new Set(img)].slice(0,4)};
}
let T=null, zle=[], kiedy=0, stan="", ile=50, trwa=false, czeka=false;
const zapisz=r=>{const a=r.map(czytaj).filter(Boolean);zle=a.filter(x=>x.zly);T=a.filter(x=>!x.zly).sort((x,y)=>x.d<y.d?-1:x.d>y.d?1:x.n-y.n);};
async function pobierz(sila){
  if(trwa) return;
  if(!T) try{const c=JSON.parse(localStorage.getItem(KEY));if(c&&Array.isArray(c.r)){zapisz(c.r);kiedy=c.t;}}catch(e){}
  if(T&&!sila&&Date.now()-kiedy<120000) return rysuj();
  trwa=true;stan="";rysuj();
  try{
    let r=[];
    for(let s=1;s<=20;s++){const o=await fetch(URLA+s,{cache:"no-store",headers:{Accept:"application/vnd.github+json"}});
      if(!o.ok) throw new Error(o.status===403||o.status===429?"limit":"siec");
      const j=await o.json();if(!Array.isArray(j)) throw new Error("siec");r=r.concat(j);if(j.length<100) break;}
    r=r.map(i=>({title:i.title,number:i.number,body:i.body,user:{login:i.user&&i.user.login},pull_request:i.pull_request?1:undefined}));
    zapisz(r);kiedy=Date.now();try{localStorage.setItem(KEY,JSON.stringify({t:kiedy,r}));}catch(e){}
  }catch(e){stan=e.message==="limit"?"GitHub chwilowo ogranicza liczbę odświeżeń. Spróbuj za kilkanaście minut.":"Nie udało się pobrać nowych wpisów. Spróbuj odświeżyć.";if(T)stan+=` Pokazuję zapis z ${new Date(kiedy).toLocaleString("pl-PL",{timeZone:TZ_PL,day:"numeric",month:"long",hour:"2-digit",minute:"2-digit"})}.`;}
  trwa=false;rysuj();
}
function licz(a){
  const suma=x=>Math.round(x.reduce((s,t)=>s+Math.round(t.p*100),0))/100, w=a.filter(t=>t.p>0), l=a.filter(t=>t.p<0);
  const wr=x=>{const z=x.filter(t=>t.p>0).length,s=x.filter(t=>t.p<0).length;return z+s?Math.round(z/(z+s)*100)+"%":"—";};
  return {sum:suma(a),n:a.length,w:w.length,l:l.length,z:a.length-w.length-l.length,wr:wr(a),aw:w.length?suma(w)/w.length:null,al:l.length?suma(l)/l.length:null,
    pf:l.length?(suma(w)/-suma(l)).toFixed(2).replace(".",","):"—",best:a.length?Math.max(...a.map(t=>t.p)):null,worst:a.length?Math.min(...a.map(t=>t.p)):null,
    lo:a.filter(t=>t.k==="Long"),sh:a.filter(t=>t.k==="Short"),wrf:wr,suma};
}
function krzywa(){
  const el=$("trcv");if(!T||!T.length){el.innerHTML='<div class="t">PnL narastająco</div><div class="empty">Wykres pojawi się po pierwszym trade’dzie.</div>';return;}
  el.innerHTML='<div class="t">PnL narastająco, trade po trade</div><svg role="img"></svg>';
  const sv=el.querySelector("svg"),W=sv.clientWidth||600,H=sv.clientHeight||230;let c=0;const v=[0,...T.map(t=>(c+=Math.round(t.p*100))/100)];
  let lo=Math.min(...v),hi=Math.max(...v);const r=hi-lo||1,y=q=>14+(hi-q)/r*(H-28),x=i=>i/(v.length-1)*(W-8)+4;
  sv.setAttribute("aria-label",`PnL narastająco: ${kw(v[v.length-1],1)} po ${T.length} trade’ach`);
  const pk=v.map((q,i)=>`${x(i).toFixed(1)},${y(q).toFixed(1)}`),kol=v[v.length-1]>=0?"var(--bull)":"var(--bear)";
  sv.setAttribute("viewBox",`0 0 ${W} ${H}`);
  sv.innerHTML=`<line x1="0" x2="${W}" y1="${y(0)}" y2="${y(0)}" stroke="#3a3f49" stroke-dasharray="4 5"/><polyline points="${pk.join(" ")}" fill="none" stroke="${kol}" stroke-width="2.5" stroke-linejoin="round"/><circle cx="${x(v.length-1)}" cy="${y(v[v.length-1])}" r="4" fill="${kol}"/>`
   +(hi>0?`<text x="4" y="11" fill="#8b919c" font-size="11.5">${kw(hi,1)}</text>`:"")+(lo<0?`<text x="4" y="${H-1}" fill="#8b919c" font-size="11.5">${kw(lo,1)}</text>`:"");
}
function rysuj(){
  if(document.body.dataset.view!=="tr") return;
  $("trod").disabled=trwa;$("trod").textContent=trwa?"Pobieram…":"Odśwież";
  const inf=stan?`<p class="trn" role="status">${esc(stan)}</p>`:"";
  if(!T){$("trsum").innerHTML='<div class="t">Wynik</div><div class="empty">'+(trwa?"Pobieram trade’y…":"Brak danych")+"</div>"+inf;$("trl").innerHTML="";krzywa();return;}
  const S=licz(T),d=dzis(),kr=(n,v,k)=>`<div><span>${n}</span><b class="${k||""}">${v}</b></div>`,k2=v=>v===null?["—",""]:[kw(v,1),kl(v)];
  const dz=S.suma(T.filter(t=>t.d===d)),mc=S.suma(T.filter(t=>t.d.slice(0,7)===d.slice(0,7)));
  $("trsum").innerHTML=`<div class="t">Wynik łącznie</div><div class="big ${kl(S.sum)}">${kw(S.sum,1)}</div>`+(S.n?`<div class="trk">
   ${kr("Win rate",S.wr)}${kr("Trade’y",S.n)}${kr("Dziś",...k2(dz))}${kr("Ten miesiąc",...k2(mc))}${kr("Średni zysk",...k2(S.aw))}${kr("Średnia strata",...k2(S.al))}
   ${kr("Najlepszy",...k2(S.best))}${kr("Najgorszy",...k2(S.worst))}${kr(`Longi (${S.lo.length})`,S.wrf(S.lo))}${kr(`Shorty (${S.sh.length})`,S.wrf(S.sh))}${kr("Zyski / straty",S.pf)}${kr("Na zero",S.z)}</div>
   <p class="trn">Win rate liczy tylko zyski i straty, bez trade’ów na zero. „Zyski / straty” to suma zysków podzielona przez sumę strat.${S.n<30?" Poniżej 30 trade’ów to jeszcze za mało, żeby oceniać skuteczność.":""}</p>`:'<p class="trn">Nie ma jeszcze żadnego trade’a.</p>')+inf;
  krzywa();
  const L=[...T].reverse();
  $("trl").innerHTML=(zle.length?`<p class="trn">Nie da się odczytać: ${zle.map(z=>`<a href="${z.url}" target="_blank" rel="noopener">wpis ${z.n}</a>`).join(", ")}. Popraw datę, kierunek albo PnL na GitHubie.</p>`:"")
   +(L.length?L.slice(0,ile).map(t=>`<div class="tr1"><div class="gr"><span class="kt"><b>${t.k}</b> · ${t.d.split("-").reverse().join(".")}${t.s?" · "+t.s:""}${t.u!==null?` · ${t.u>0?"+":""}${String(t.u).replace(".",",").replace("-","−")} pkt`:""}</span><span class="pn ${kl(t.p)}">${kw(t.p,1)}</span></div>
     ${t.op?`<p>${esc(t.op)}</p>`:""}${t.img.map(u=>`<a href="${u}" target="_blank" rel="noopener"><img src="${u}" alt="Zrzut z trade’a" loading="lazy"></a>`).join("")}<a href="${t.url}" target="_blank" rel="noopener">Wpis na GitHubie</a></div>`).join("")
     +(L.length>ile?`<button class="trb dr" id="trwi">Pokaż starsze (${L.length-ile})</button>`:""):'<div class="empty">Tu pojawią się trade’y.</div>');
  $("trl").querySelectorAll("img").forEach(i=>i.onerror=()=>{i.replaceWith("Zobacz zrzut");});
  if($("trwi"))$("trwi").onclick=()=>{ile+=50;rysuj();};
}
$("fd").value=dzis();
$("trop").onclick=()=>{const f=$("trf");f.hidden=!f.hidden;$("trop").setAttribute("aria-expanded",!f.hidden);$("trop").textContent=f.hidden?"Dodaj trade":"Zwiń";};
$("trf").onsubmit=e=>{e.preventDefault();
  const d=$("fd").value,p=liczba($("fp").value),uv=$("fu").value.trim(),u=uv?liczba(uv):null,k=$("fk").value;
  const b=!dataOk(d)?["fd","Podaj poprawną datę."]:p===null?["fp","Wpisz PnL jako liczbę, na przykład 250 albo -120,50."]:uv&&u===null?["fu","Punkty muszą być liczbą albo zostaw puste."]:null;
  $("trerr").textContent=b?b[1]:"";if(b){$(b[0]).focus();return;}
  const body=`Data: ${d}\nKierunek: ${k}\nPnL: ${p}\n${u!==null?`Punkty: ${u}\n`:""}Sesja: ${$("fs").value}\n\nOpis:\n${$("fo").value.trim()}\n`;
  czeka=true;window.open(`${GH}/issues/new?title=${encodeURIComponent(`Trade ${d} ${k} ${p>0?"+":""}${p}$`)}&body=${encodeURIComponent(body)}`,"_blank","noopener");
};
$("trf").oninput=()=>{$("trerr").textContent="";};
$("trod").onclick=()=>pobierz(true);
addEventListener("focus",()=>{if(czeka&&document.body.dataset.view==="tr"){czeka=false;pobierz(true);}});
addEventListener("widok",()=>{if(document.body.dataset.view==="tr")pobierz(false);});
let w0=0;new ResizeObserver(()=>{const w=G.clientWidth;if(w&&w!==w0){w0=w;krzywa();}}).observe(G);
if(document.body.dataset.view==="tr")pobierz(false);
})();
