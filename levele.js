// levele.js: zakładka „Levele” jako wykres 5m w stylu TradingView, na wzór indykatora NQ Predict.
// Dane: D.lv2 (świece, boxy, historia boxów). Bez nowych pól działa na starym k[] i touched[]. Podpina się pod window.render().
(function(){
const css=`
[data-view=lev] .g:not(#levg),[data-view=lev] .mkt{display:none}body:not([data-view=lev]) #levg{display:none}
#levg>*{grid-column:1/-1}#levg details{margin:0}
#levg button:focus-visible,#levg summary:focus-visible,#levg input:focus-visible,#lvcv:focus-visible{outline:2px solid var(--acc);outline-offset:2px}
.lvd{padding:0 24px}.lvd>summary{display:flex;align-items:center;gap:6px 12px;min-height:52px;list-style:none;color:var(--mut)}.lvd>summary::-webkit-details-marker{display:none}
.lvd>summary:after{content:"";flex:none;width:8px;height:8px;border:solid var(--mut);border-width:0 2px 2px 0;transform:rotate(45deg) translate(-2px,-2px);margin-left:auto}.lvd[open]>summary:after{transform:rotate(225deg) translate(-2px,-2px)}
.lvd>summary b{color:var(--tx);font:600 16px var(--sf);letter-spacing:-.01em}.lvd>div{padding-bottom:20px}
#lvnow .nb{gap:0}#lvnow .nb h3,#lvnow .nb>div:first-child>.t:first-child{display:none}
#lvw{padding:18px}
.lvtop{display:flex;flex-wrap:wrap;gap:10px 20px;align-items:flex-end;margin-bottom:14px}
.lvf{border:0;margin:0;padding:0;min-width:0}.lvf legend{padding:0;margin-bottom:5px;font:500 12px var(--sf);color:var(--mut)}
.lvs{display:inline-flex;background:var(--card2);border-radius:12px}
.lvs button,.lvb{border:0;background:transparent;color:var(--mut);font:600 13px var(--sf);min-height:40px;min-width:44px;padding:0 11px;border-radius:12px;cursor:pointer;white-space:nowrap}
.lvs button[aria-pressed=true]{background:var(--tx);color:var(--bg)}
.lvts{display:flex;gap:6px;flex-wrap:wrap}.lvb{background:var(--card2)}.lvts .lvb{border:1px solid transparent}
.lvts .lvb[aria-pressed=true]{background:rgba(129,140,248,.16);border-color:var(--acc);color:var(--tx)}
.lvb:disabled{opacity:.4;cursor:default}@media(hover:hover){.lvs button:hover,.lvb:not(:disabled):hover{color:var(--tx)}.lvs button[aria-pressed=true]:hover{color:var(--bg)}}
#lvbias{margin-left:auto;align-self:center;text-align:right;font:500 13px/1.45 var(--sf);color:var(--mut)}#lvbias b{display:block;font:600 16px var(--sf);color:var(--tx)}#lvbias .up{color:#4ade80}#lvbias .dn{color:#fb7185}
#lvbox{position:relative}#lvbox.cof #lvcv{border-color:var(--neu)}
#lvcv{display:block;width:100%;height:600px;border:1px solid var(--line);border-radius:14px;background:#0f1013;touch-action:pan-y;cursor:crosshair;-webkit-user-select:none;user-select:none;-webkit-tap-highlight-color:transparent}#lvcv.ch{cursor:grabbing}
#lvleg,#lvpan{position:absolute;left:8px;pointer-events:none;background:rgba(15,16,19,.8);border-radius:6px;padding:2px 6px;color:var(--mut);font:500 12px/1.5 var(--sf);font-variant-numeric:tabular-nums}
#lvleg{top:7px;max-width:calc(100% - 84px)}#lvleg b{color:var(--tx);font-weight:500}#lvleg .cf{color:#facc15;font-weight:600;font-size:14px;margin-right:12px}#lvleg span{margin-right:8px;white-space:nowrap}
#lvpan{top:33px}#lvpan b{color:var(--tx);font-weight:500}#lvpan:empty,#lvleg:empty{display:none}
.lvbar{display:flex;gap:8px;align-items:center;margin-top:12px}#lvrw{display:flex;gap:8px;align-items:center;flex:1;min-width:0}#lvrw[hidden],#lvlive[hidden]{display:none}
#lvrg{flex:1;min-width:0;width:100%;height:40px;margin:0;accent-color:var(--acc);cursor:pointer;background:transparent}
.lvn{margin:12px 0 0;font:400 13.5px/1.5 var(--sf);color:var(--mut);max-width:110ch;text-wrap:pretty}
#lvli .lh{display:flex;flex-wrap:wrap;gap:4px 16px;justify-content:space-between}
.lvg{display:grid;grid-template-columns:repeat(auto-fill,minmax(270px,1fr));gap:10px;margin-top:12px}
.lvi{display:flex;flex-direction:column;justify-content:flex-start;width:100%;text-align:left;border:1px solid transparent;background:var(--card2);color:var(--mut);border-radius:14px;padding:12px 14px;font:400 13px/1.45 var(--sf);cursor:pointer}
.uw{color:#facc15}#lvuwg{margin:0 0 12px;font-weight:600;font-size:14px}.lvi[aria-pressed=true]{border-color:var(--tx)}.lvi.cel strong{color:#a5b4fc}
.lvi .r{display:flex;justify-content:space-between;align-items:baseline;gap:10px;color:var(--tx)}.lvi .r span{font:500 16px var(--mf)}.lvi strong{font:600 20px var(--sf);letter-spacing:-.02em}.lvi em{display:block;font-style:normal;font-weight:600;color:var(--tx);margin-top:4px}.lvi em.ok{color:#4ade80}
.lvjak{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:20px 36px}.lvjak td:not(:first-child),.lvjak th:not(:first-child){text-align:right;font-variant-numeric:tabular-nums}
.sro{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap}
@media(max-width:900px){.lvjak{grid-template-columns:minmax(0,1fr)}}
@media(max-width:620px){.lvd{padding:0 14px}.lvd>summary{flex-wrap:wrap;padding:10px 20px 10px 0;position:relative;gap:0 10px}.lvd>summary:after{position:absolute;right:4px;top:22px}#lvw{padding:12px}
 #lvcv{height:440px}.lvtop{gap:10px 12px;margin-bottom:12px}.lvs button{min-width:40px;padding:0 6px}.lvts{gap:5px}.lvts .lvb{padding:0 9px}
 #lvbias{margin:0;text-align:left;width:100%}#lvpan{position:static;background:none;padding:10px 2px 0;font-size:13px}#lvleg{top:5px;left:5px;font-size:11.5px;max-width:calc(100% - 74px)}#lvleg span{margin-right:5px}#lvleg .cf{font-size:13px;display:block}
 .lvbar{flex-wrap:wrap}#lvlive{margin-left:auto}#lvrw{flex-basis:100%}.lvjak th,.lvjak td{padding:8px 5px;font-size:12.5px}}`;
const st=document.createElement("style");st.textContent=css;document.head.appendChild(st);
const $=i=>document.getElementById(i), M5=300000, FADE=[89,85,74,67,56,47,58,67,77,86,88].map(x=>1-x/100);
const nf2=new Intl.NumberFormat("pl-PL",{minimumFractionDigits:2,maximumFractionDigits:2}), nf1=new Intl.NumberFormat("pl-PL",{maximumFractionDigits:1});
const n0=x=>nf2.format(x), n1=x=>nf1.format(x), P=x=>Math.round(x*100)+"%", ok=x=>typeof x==="number"&&isFinite(x), lub=(...a)=>a.find(ok);
const fD=new Intl.DateTimeFormat("pl-PL",{timeZone:TZ_PL,weekday:"short"}), fG=new Intl.DateTimeFormat("pl-PL",{timeZone:TZ_PL,hour:"2-digit",minute:"2-digit"});
const fC=tz=>new Intl.DateTimeFormat("en-CA",{timeZone:tz,year:"numeric",month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit",hourCycle:"h23"});
const cPL=fC(TZ_PL), cNY=fC(TZ_NY), roz=(f,t)=>{const m=f.format(t).match(/\d+/g);return {d:m[0]+m[1]+m[2],dm:m[2]+"."+m[1],m:+m[3]*60+ +m[4]};};
const godz=t=>fG.format(t), dzien=t=>`${fD.format(t).replace(".","")} ${roz(cPL,t).dm}`, dzNY=t=>roz(cNY,t+6*36e5).d;   // doba handlu NQ zaczyna się o 18:00 w Nowym Jorku

// ustawienia widoku: tylko ukrywają, niczego nie przeliczają
const KL="nqLevele1", U={p:0,n:3,b:true,em:true,g:true,k:true};
try{const z=JSON.parse(localStorage.getItem(KL)||"{}");if([0,70,80,90].includes(z.p))U.p=z.p;if([1,2,3].includes(z.n))U.n=z.n;for(const x of ["b","em","g","k"])if(typeof z[x]==="boolean")U[x]=z[x];}catch(e){}
const zapisz=()=>{try{localStorage.setItem(KL,JSON.stringify(U));}catch(e){}};

const G=document.createElement("div");G.className="g";G.id="levg";
const seg=(k,t,a,s)=>`<fieldset class="lvf"><legend>${t}</legend><div class="lvs">${a.map(v=>`<button type="button" data-k="${k}" data-v="${v}">${v===0?"Wszystkie":v+s}</button>`).join("")}</div></fieldset>`;
G.innerHTML=`<details class="c lvd" id="lvnow"><summary><b></b><span class="t"></span></summary><div class="nb"></div></details>
<div class="c" id="lvw"><p class="uw" id="lvuwg" role="status" hidden></p><div class="lvtop">${seg("p","Szansa od",[0,70,80,90],"%")}${seg("n","Boxy z każdej strony",[1,2,3],"")}
 <div class="lvts" role="group" aria-label="Co pokazać na wykresie">${[["b","Bąble"],["em","Expected move"],["g","Gamma"],["k","Bias"]].map(([k,t])=>`<button type="button" class="lvb" data-t="${k}">${t}</button>`).join("")}</div><div id="lvbias"></div></div>
 <div id="lvbox"><canvas id="lvcv" tabindex="0" role="img"></canvas><div id="lvleg"></div><div id="lvpan"></div></div>
 <div class="lvbar"><button type="button" class="lvb" id="lvzm" aria-label="Oddal wykres">−</button><button type="button" class="lvb" id="lvzp" aria-label="Przybliż wykres">+</button><button type="button" class="lvb" id="lvz0">Reset</button><button type="button" class="lvb" id="lvlive">Na żywo</button>
 <div id="lvrw"><button type="button" class="lvb" id="lvm5">−5 min</button><input type="range" id="lvrg" min="0" step="1" aria-label="Cofanie w czasie"><button type="button" class="lvb" id="lvp5">+5 min</button></div></div>
 <p class="lvn" id="lvuw"></p><p class="lvn" id="lvpod"></p><div class="sro" aria-live="polite" id="lvsr"></div></div>
<div class="c" id="lvli"></div>
<details class="c lvd" id="lvhow"><summary><span>Jak to czytać i jak często cena się odbija</span></summary><div class="lvjak"></div></details>`;
document.querySelector(".g").after(G);
const cv=$("lvcv"), cx=cv.getContext("2d"), box=$("lvbox");

// ---------- dane ----------
let V=null, C=[], HI=null, TO=[], idx=new Map(), jest=false, doba=0, polnoc=-1;   // C: świece {t,o,h,l,c,m,dm}; TO: dotknięte boxy ze starych danych; doba: pierwsza świeca dzisiejszej doby
let S={b:[],ile:0,px:null}, cutT=null, SEL=null, vR=null, bw=null, X=null;         // cofnięcie (czas świecy), wybrany box, prawa krawędź (indeks), szerokość świecy, celownik
const last=()=>C.length-1, cut=()=>cutT==null?last():idx.get(cutT)??last();
function swiece(v){
  const K=v.kh, git=b=>ok(b.t)&&ok(b.o)&&ok(b.h)&&ok(b.l)&&ok(b.c);
  if(K&&Array.isArray(K.r)&&K.r.length&&ok(K.c0)){
    let t=Date.parse(K.t0),pc=K.c0;const a=[];
    for(const r of K.r){const [dt,x,y,u,d]=r||[];t+=dt*M5;const o=pc+x,c=o+y;a.push({t,o:o/4,h:(Math.max(o,c)+u)/4,l:(Math.min(o,c)-d)/4,c:c/4});pc=c;}
    if(a.every(git)) return [a,true];
  }
  return [(Array.isArray(v.k)?v.k:[]).filter(Array.isArray).map(b=>({t:Date.parse(b[4]),o:b[0],h:b[1],l:b[2],c:b[3]})).filter(git),false];
}
function wczytaj(){
  const v=D&&D.lv2||null; if(v===V&&V) return;
  const old=C, oR=vR, oc=old.length?cut():0; let nowe=false; V=v; [C,nowe]=v?swiece(v):[[],false];
  idx=new Map(C.map((b,i)=>[b.t,i])); C.forEach(b=>{const r=roz(cPL,b.t);b.m=r.m;b.dm=r.dm;});
  HI=nowe&&Array.isArray(v.hist)?v.hist.filter(h=>h&&ok(h.a)&&ok(h.b)&&ok(h.mid)&&ok(h.h)):null; jest=!!HI&&C.length>1;
  TO=!HI&&v?(v.touched||[]).map(t=>({d:idx.get(Date.parse(t.t)),mid:t.mid,h:t.h})).filter(t=>t.d!=null&&ok(t.mid)&&ok(t.h)):[];
  if(cutT!=null&&(!jest||!idx.has(cutT))) cutT=null;
  // przesunięty wykres zostaje na tych samych świecach; gdy widać było koniec, idzie za nową ceną
  if(oR!=null&&old.length&&C.length){const i=idx.get(old[oc].t);if(i==null)vR=null;else vR=oR+(oR>=oc&&cutT==null?last()-oc:i-oc);}
  X=null; if(!C.length){doba=0;polnoc=-1;return;}
  const dz=dzNY(C[last()].t); doba=last(); while(doba>0&&dzNY(C[doba-1].t)===dz) doba--;
  polnoc=C.findIndex((b,i)=>i>=doba&&roz(cNY,b.t).m<17*60);
}
const dzis=()=>cut()>=doba;
const kier=()=>{const k=V&&V.kier;return k&&typeof k==="object"&&k.dir!=null?k:null;};
const celuj=()=>{const k=kier();return U.k&&cutT==null&&k&&k.dir&&k.aktualny!==false&&ok(k.cel)?k.cel:null;};
// boxy stojące przed ceną w oglądanej chwili, już po filtrach; „ile” to liczba przed filtrami
function stojace(){
  if(!V||!C.length) return {b:[],ile:0,px:null};
  const i=cut(), px=cutT==null?lub(V.px,C[i].c):C[i].c, cel=celuj();
  const a=cutT==null?(V.boxes||[]).filter(b=>b&&ok(b.mid)&&ok(b.p)).map(b=>({key:"z"+b.mid,up:b.side==="up",mid:b.mid,h:ok(b.hi-b.lo)?b.hi-b.lo:8,p:b.p,s:b["siła"],z:(b.zrodla||[]).join(", "),p1h:b.p1h,uw:b.uw}))
    :HI.map(h=>[h,h.a<=i&&i<=h.b&&Array.isArray(h.pp)?h.pp[i-h.a]:null]).filter(z=>ok(z[1])).map(([h,p])=>({key:h.a+"_"+h.mid,up:h.s>0,mid:h.mid,h:h.h,p:p/100,s:h.sila,z:h.z,H:h}));
  const w=[];for(const up of [true,false]) w.push(...a.filter(b=>b.up===up&&Math.round(b.p*100)>=U.p).sort((x,y)=>Math.abs(x.mid-px)-Math.abs(y.mid-px)).slice(0,U.n));
  w.forEach(b=>b.cel=cel!=null&&Math.abs(b.mid-cel)<.01);
  return {b:w,ile:a.length,px};
}
const dotkniete=()=>{const i=cut();return HI?HI.filter(h=>h.d!=null&&h.d<=i&&(!U.p||ok(h.p)&&Math.round(h.p*100)>=U.p)):TO;};

// boxy, do których cena nie doszła do 16:00 NY: widać je dopiero, gdy wynik jest już znany
const chybione=()=>{const i=cut();return HI?HI.filter(h=>h.koniec&&h.do16==null&&ok(h.p)&&ok(h.e)&&i>=h.e-1&&Math.round(h.p*100)>=U.p):[];};

// ---------- rysowanie ----------
let W=0,H=0,mob=false,AX=62,rez=0,q=0,LY=null,legT="";
const DOL=24, FN=(w,s)=>`${w} ${s}px Geist,"Geist Sans",system-ui,sans-serif`;
const plan=()=>{if(!q)q=requestAnimationFrame(()=>{q=0;rys();});};
const pw=()=>W-AX, etyk=()=>mob?86:S.b.some(b=>b.cel)?142:96, zapas=()=>10.5+etyk()/bw;
const bwMin=()=>Math.max(.5,Math.min(2,(pw()-etyk())/(C.length+12))), bw0=()=>Math.max(1,(pw()-etyk())/(Math.min(C.length,mob?46:112)+11));
const prawa=()=>vR==null?cut()+zapas():vR;
function trzymaj(){
  bw=Math.min(40,Math.max(bwMin(),bw||bw0())); if(vR==null) return;
  const n=pw()/bw; vR=Math.min(cut()+Math.max(zapas(),n*.6),Math.max(Math.min(n*.4,cut()),vR));
}
function rozmiar(){
  const w=cv.clientWidth,h=cv.clientHeight; if(!w||!h) return false; const r=Math.min(3,window.devicePixelRatio||1);
  if(cv.width!==Math.round(w*r)||cv.height!==Math.round(h*r)){cv.width=Math.round(w*r);cv.height=Math.round(h*r);}
  W=w;H=h;mob=innerWidth<=620;AX=mob?61:66;cx.setTransform(r,0,0,r,0,0);return true;
}
function podzial(z,c){const e=Math.pow(10,Math.floor(Math.log10(z/c)));return [1,2,2.5,5,10].map(m=>m*e).find(s=>z/s<=c)||10*e;}
function tekst(t,x,y,kol,f,al,tlo){
  cx.font=f;cx.textAlign=al||"left";if(tlo){const w=cx.measureText(t).width,x0=al==="right"?x-w:al==="center"?x-w/2:x;cx.fillStyle="rgba(15,16,19,.78)";cx.fillRect(x0-3,y-8,w+6,16);}
  cx.fillStyle=kol;cx.fillText(t,x,y+.5);
}
function pasek(b,x1,x2,y,min,kol,moc=1){
  const h=Math.max(min,y(b.mid-b.h/2)-y(b.mid+b.h/2)),t=y(b.mid)-h/2,s=h/11;cx.fillStyle=kol||"#fff";
  FADE.forEach((a,i)=>{cx.globalAlpha=Math.min(1,a*moc*(kol?1.6:1));cx.fillRect(x1,t+i*s,x2-x1,s);});cx.globalAlpha=1;return h;
}
function linia(x1,x2,y,kol,d){cx.strokeStyle=kol;cx.lineWidth=1;cx.setLineDash(d||[]);cx.beginPath();cx.moveTo(x1,y);cx.lineTo(x2,y);cx.stroke();cx.setLineDash([]);}
function pion(x,h,kol){cx.fillStyle=kol;cx.fillRect(Math.round(x),0,1,h);}
function znak(y,t,kol,tlo,b){cx.fillStyle=tlo;cx.fillRect(pw()+1,y-8.5,AX-1,17);tekst(t,pw()+(mob?5:7),y,kol,FN(b?600:500,11));}
function rys(){
  if(document.body.dataset.view!=="lev"||!rozmiar()) return;
  cx.clearRect(0,0,W,H);cx.textBaseline="middle";LY=null;
  if(!C.length){legT=$("lvleg").innerHTML="";tekst("Levele pojawią się po najbliższym przeliczeniu.",W/2,H/2,"#8b919c",FN(500,mob?12:14),"center");return;}
  trzymaj();
  const PW=pw(), PH=H-DOL, R=prawa(), ci=cut(), x=i=>PW-(R-i)*bw, i0=Math.max(0,Math.floor(R-PW/bw)), i1=Math.min(ci,Math.ceil(R));
  const B=S.b, widB=x(ci+2)<PW-20; let lo=Infinity,hi=-Infinity;
  for(let i=i0;i<=i1;i++){const b=C[i];if(b.l<lo)lo=b.l;if(b.h>hi)hi=b.h;}
  const zas=Math.max((hi-lo)*.6,(ok(V.em)?V.em:0)*.25,60), l0=lo, h0=hi;
  if(widB) for(const b of B){const a=b.mid-b.h/2,c=b.mid+b.h/2;if(b.key===SEL||(a>l0-zas&&c<h0+zas)){lo=Math.min(lo,a);hi=Math.max(hi,c);}}
  if(hi-lo<8){const m=(hi+lo)/2;lo=m-4;hi=m+4;}
  const gora=rez+14, dz=PH-gora-16, y=v=>gora+(hi-v)/(hi-lo)*dz, cena=yy=>hi-(yy-gora)/dz*(hi-lo);
  LY={x,y,R,PW,PH,ci};
  // siatka i skala czasu
  const kr=podzial((hi-lo)*PH/dz,PH/(mob?52:58)), siatka=[];
  for(let v=Math.ceil(cena(PH)/kr)*kr;y(v)>4;v+=kr){const yy=y(v);if(yy<PH-4){linia(0,PW,Math.round(yy)+.5,"#1a1c21");siatka.push([yy,v]);}}
  const krok=[15,30,60,120,240,480,720,1440].find(m=>m/5*bw>=(mob?58:78))||1440;
  cx.save();cx.beginPath();cx.rect(0,0,PW,H);cx.clip();
  const nd=i=>i>0&&C[i-1].dm!==C[i].dm, dni=[];let pop=-99;
  for(let i=i0;i<=i1;i++) if(nd(i)&&x(i)-(dni.length?dni[dni.length-1]:-99)>60&&x(i)>26&&x(i)<PW-26){dni.push(x(i));pion(x(i),PH,"#30343c");tekst(dzien(C[i].t),x(i),PH+12,"#f3f4f6",FN(600,11),"center");}
  for(let i=i0;i<=i1;i++){const xx=x(i);if(nd(i)||C[i].m%krok||xx<18||xx>PW-18)continue;pion(xx,PH,"#1a1c21");if(xx-pop<44||dni.some(d=>Math.abs(d-xx)<50))continue;tekst(godz(C[i].t),xx,PH+12,"#8b919c",FN(400,11),"center");pop=xx;}
  cx.beginPath();cx.rect(0,0,PW,PH);cx.clip();
  // linie: tylko dzisiejsza doba, nigdy nie rozciągają skali
  const LN=[], dod=(v,n,od,kol,d)=>{if(ok(v)&&od>=0&&od<=ci)LN.push({v,n,od,kol,d});};
  if(dzis()){
    if(U.em){const e=V.emT?C.findIndex(b=>b.t>=Date.parse(V.emT)):-1,od=e>=0?e:doba,em=ok(V.pdc)&&ok(V.em);
      dod(lub(V.em_hi,em?V.pdc+V.em:null),"+EM",od,"#a9afb9",[6,5]);dod(lub(V.em_lo,em?V.pdc-V.em:null),"−EM",od,"#a9afb9",[6,5]);}
    dod(V.o18,"open 18:00 NY",doba,"#9aa0ab",[2,4]);dod(V.o0,"open 0:00 NY",polnoc,"#9aa0ab",[2,4]);
    if(U.g&&V.gamma){dod(V.gamma.call,"Call wall",doba,"#c4b5fd",[10,4]);dod(V.gamma.put,"Put wall",doba,"#c4b5fd",[10,4]);dod(V.gamma.flip,"Gamma flip",doba,"#c4b5fd",[3,3]);}
    const k=kier();if(U.k&&k&&k.dir&&k.aktualny!==false)dod(k.inv,"Bias przestaje być ważny",doba,"#facc15",[8,4]);
  }
  const widL=LN.filter(l=>{const yy=y(l.v);return yy>3&&yy<PH-3&&x(l.od)<PW;});
  for(const l of widL) linia(Math.max(0,x(l.od)),Math.min(PW,x(ci+10)),Math.round(y(l.v))+.5,l.kol,l.d);
  // dotknięte boxy
  const T=dotkniete().filter(t=>x(t.d+4)>0&&x(t.d-4)<PW);
  for(const t of T) pasek(t,x(t.d-4),x(t.d+4),y,5);
  cx.setLineDash([3,3]);cx.lineWidth=1;cx.strokeStyle="rgba(255,255,255,.34)";
  for(const h of chybione()){const a=x(h.a),b=x(h.b),t=y(h.mid+h.h/2);if(b<0||a>PW)continue;cx.strokeRect(a,Math.round(t)+.5,Math.max(4,b-a),Math.max(4,y(h.mid-h.h/2)-t));}
  cx.setLineDash([]);
  // świece
  const cw=Math.max(1,bw*.68);
  for(let i=i0;i<=i1;i++){const b=C[i],xx=x(i),a=y(Math.max(b.o,b.c)),k=y(Math.min(b.o,b.c));
    cx.fillStyle=b.c>=b.o?"#22c55e":"#f43f5e";cx.fillRect(xx-.5,y(b.h),1,Math.max(1,y(b.l)-y(b.h)));if(bw>=1.6)cx.fillRect(xx-cw/2,a,cw,Math.max(1,k-a));}
  const py=y(S.px);if(py>0&&py<PH)linia(Math.max(0,x(ci)),PW,Math.round(py)+.5,"rgba(243,244,246,.7)",[2,3]);
  // bąble: największy wolumen ma pierwszeństwo, nachodzące mniejsze pomijamy
  if(U.b){const Z=[];for(const t of T.filter(t=>ok(t.v)).sort((a,b)=>b.v-a.v)){
    const k=t.v>=3?3:t.v>=2?2:t.v>=1.3?1:0,r=[12,15,19,24][k]-(mob?1.5:0),bx=x(t.d),by=y(t.mid);if(by<r||by>PH-r||Z.some(z=>Math.hypot(z[0]-bx,z[1]-by)<z[2]+r+2))continue;Z.push([bx,by,r]);
    cx.beginPath();cx.arc(bx,by,r,0,7);cx.fillStyle=(t.x||0)>=0?"rgba(16,124,65,.74)":"rgba(196,32,66,.74)";cx.fill();
    tekst(t.v.toFixed(1).replace(".",",")+"x",bx,by,"#fff",FN(600,[10,11,12,13.5][k]),"center");}}
  // podpisy linii po lewej, za panelem
  const LB=[], pan=mob?0:$("lvpan").offsetWidth, pr=pan?pan+18:0;
  for(const l of widL.sort((a,b)=>b.v-a.v)){cx.font=FN(500,11);const w=cx.measureText(l.n).width+8;let yy=y(l.v)-9;if(yy<9)yy=y(l.v)+9;let xx=Math.max(6,x(l.od)+4);if(yy<rez+10)xx=Math.max(xx,pr);
    for(let g=0;g<8;g++){const z=LB.find(z=>Math.abs(z[1]-yy)<15&&xx<z[0]+z[2]&&z[0]<xx+w);if(!z)break;xx=z[0]+z[2]+4;}
    if(xx+w>PW)continue;LB.push([xx,yy,w]);tekst(l.n,xx,yy,l.kol,FN(500,11),"left",true);}
  // stojące boxy przed ceną, od +2 do +10 świec
  const tagi=[], zy=[];let gu=rez+12,gd=PH-10;
  if(widB){
    const xa=x(ci+2),xb=x(ci+10),po=[],poza=[];
    for(const b of B){const yy=y(b.mid);if(yy<4||yy>PH-4){poza.push(b);continue;}
      const h=pasek(b,xa,xb,y,7,b.cel?"#818cf8":b.uw?"#eab308":null,ok(b.p)&&b.p<.4?.45:1);if(b.key===SEL){linia(0,PW,Math.round(yy)+.5,"rgba(255,255,255,.55)",[1,3]);cx.strokeStyle="#fff";cx.lineWidth=1.5;cx.strokeRect(xa-2,yy-h/2-2,xb-xa+4,h+4);}
      po.push({b,yy,ty:yy,w:b.cel?(mob?44:31):17});tagi.push({y:yy,t:n0(b.mid),kol:b.cel?"#c7d2fe":"#f3f4f6",tlo:b.cel?"#312e81":"#2a2e36",pr:b.cel?1:2});}
    po.sort((a,b)=>a.yy-b.yy);for(let i=1;i<po.length;i++)po[i].ty=Math.max(po[i].ty,po[i-1].ty+po[i-1].w);
    for(let i=po.length-1,g=PH-4;i>=0;i--){po[i].ty=Math.min(po[i].ty,g-po[i].w+8);g=po[i].ty-8;}
    for(const {b,yy,ty} of po){zy.push([ty-9,ty+(b.cel?(mob?36:23):9)]);const kol=b.cel?"#a5b4fc":b.uw?"#facc15":b.p<.4?"#8b919c":"#f3f4f6",f=FN(600,mob?11.5:12.5),t=P(b.p)+(ok(b.s)?" · siła "+n1(b.s):"")+(b.uw?" !":"");cx.font=f;const tx=Math.min(xb+6,PW-cx.measureText(t).width-4);
      if(Math.abs(ty-yy)>5){cx.strokeStyle="rgba(255,255,255,.3)";cx.lineWidth=1;cx.beginPath();cx.moveTo(xb,yy);cx.lineTo(xb+5,ty);cx.stroke();}
      tekst(t,tx,ty,kol,f,"left",true);if(b.cel)(mob?["najbliższy","w stronę biasu"]:["najbliższy w stronę biasu"]).forEach((s,i)=>{const fs=FN(500,mob?10.5:11.5);cx.font=fs;tekst(s,Math.min(tx,PW-cx.measureText(s).width-4),ty+15+i*13,kol,fs,"left",true);});}
    for(const b of poza.sort((a,c)=>Math.abs(a.mid-S.px)-Math.abs(c.mid-S.px))){const u=b.mid>S.px;tekst(`${u?"↑":"↓"} ${n0(b.mid)} · ${P(b.p)}`,PW-6,u?gu:gd,b.cel?"#a5b4fc":"#c9cdd4",FN(500,11),"right",true);if(u)gu+=17;else gd-=17;}
  }
  // linie poza widokiem: strzałka z ceną przy krawędzi, żeby przełącznik zawsze coś pokazywał
  for(const l of LN.filter(l=>{const yy=y(l.v);return yy<=3||yy>=PH-3;}).sort((a,b)=>Math.abs(a.v-S.px)-Math.abs(b.v-S.px))){
    const u=l.v>S.px;for(let g=0,z;g<9&&(z=zy.find(z=>(u?gu:gd)+8>z[0]&&(u?gu:gd)-8<z[1]));g++)if(u)gu=z[1]+9;else gd=z[0]-9;if((u?gu:gd)>PH*.42&&u||!u&&gd<PH*.58)continue;tekst(`${u?"↑":"↓"} ${l.n} ${n0(l.v)}`,PW-6,u?gu:gd,l.kol,FN(500,11),"right",true);if(u)gu+=17;else gd-=17;}
  cx.restore();
  // skala ceny
  cx.fillStyle="#24272e";cx.fillRect(PW,0,1,H);cx.fillRect(0,PH,W,1);
  if(py>-8&&py<PH+8)tagi.push({y:py,t:n0(S.px),kol:"#0a0b0d",tlo:"#f3f4f6",pr:0,b:1});
  const zaj=[], wolne=v=>v>8&&v<PH-8&&!zaj.some(s=>Math.abs(s-v)<17);
  for(const t of tagi.sort((a,b)=>a.pr-b.pr)){let yy=Math.min(PH-9,Math.max(9,t.y));
    if(!wolne(yy)){yy=zaj.flatMap(s=>[s-17,s+17]).filter(wolne).sort((a,b)=>Math.abs(a-t.y)-Math.abs(b-t.y))[0];if(yy==null||Math.abs(yy-t.y)>40)continue;}
    zaj.push(yy);znak(yy,t.t,t.kol,t.tlo,t.b);}
  for(const [yy,v] of siatka)if(!zaj.some(s=>Math.abs(s-yy)<15))tekst(kr<1?n0(v):n1(v),PW+(mob?5:7),yy,"#8b919c",FN(400,11));
  // celownik
  let ii=null;
  if(X&&X.x>=0&&X.x<=PW){
    ii=Math.round(R-(PW-X.x)/bw);if(ii<0||ii>ci)ii=null;const sx=Math.round(ii!=null?x(ii):X.x)+.5,kol="rgba(243,244,246,.45)";
    cx.strokeStyle=kol;cx.lineWidth=1;cx.setLineDash([4,4]);cx.beginPath();cx.moveTo(sx,0);cx.lineTo(sx,PH);cx.stroke();cx.setLineDash([]);
    if(ii!=null){const t=`${dzien(C[ii].t)}, ${godz(C[ii].t)}`;cx.font=FN(500,11);const w=cx.measureText(t).width+14,xx=Math.min(PW-w/2,Math.max(w/2,sx));cx.fillStyle="#3a3f49";cx.fillRect(xx-w/2,PH+2,w,DOL-4);tekst(t,xx,PH+12,"#fff",FN(500,11),"center");}
    if(X.y<PH){linia(0,PW,Math.round(X.y)+.5,kol,[4,4]);znak(X.y,n0(cena(X.y)),"#fff","#4b5563",1);}
  }
  legenda(ii??ci,ii!=null);
}
function legenda(i,cel){
  const b=C[i], c=(n,v)=>`<span>${n} <b>${n0(v)}</b></span>`;
  let h=(cutT!=null?`<span class="cf">Cofnięto do: ${dzien(cutT+M5)}, ${godz(cutT+M5)}</span>`:"")+(cel?`<span>${dzien(b.t)}, <b>${godz(b.t)}</b></span> `:mob?"":"<span>NQ 5m</span>")+(cel||!mob?[c("O",b.o),c("H",b.h),c("L",b.l),c("C",b.c)].join(" "):"");
  if(cel) for(const t of dotkniete().filter(t=>t.d===i&&ok(t.v)).slice(0,3)) h+=`<div>Box ${n0(t.mid)}: wolumen ${n1(t.v)}x średniej${ok(t.x)&&Math.abs(t.x)>=.05?`, szacowana przewaga ${t.x>0?"kupujących":"sprzedających"} ${P(Math.abs(t.x))}`:""}</div>`;
  if(h!==legT){legT=h;$("lvleg").innerHTML=h;}
}

// ---------- napisy obok wykresu ----------
function panel(){
  const L=[], b=x=>`<b>${x}</b>`;
  if(V&&C.length&&dzis()){
    const h=V.traf;if(cutT==null&&h&&h.n>=30)L.push(`Cena doszła do boxa: ${b(`${h.doszla}/${h.n} (${P(h.doszla/h.n)})`)}, prognoza ${P(h.prog)}`);
    const e=[ok(V.em)?`Expected move: ${b(`±${Math.round(V.em)} pkt`)}`:"",ok(V.vix)?`VIX ${b(n1(V.vix))}`:"",ok(V.pcr)?`Put/call ${b(n0(V.pcr))}`:""].filter(Boolean);if(e.length)L.push(e.join(" · "));
    const g=V.gamma;if(g&&typeof g.dodatnia==="boolean")L.push(g.dodatnia?`Gamma ${b("dodatnia")}: ruchy zwykle spokojniejsze`:`Gamma ${b("ujemna")}: ruchy zwykle szybsze`);
  }
  $("lvpan").innerHTML=L.map(x=>`<div>${x}</div>`).join("");
  const k=kier(), el=$("lvbias"); let t="";
  if(k&&U.k&&(cutT==null||dzis())){
    const n=esc(k.nazwa||"Bias"), z=cutT!=null?"To bias z teraz, a nie z tej chwili":"";
    if(k.aktualny===false) t=`<b>${n}</b>${z||"Bias już nieważny"}`;
    else if(!k.dir) t=`<b>${n}</b>${z||`Prawie 50/50${ok(k.p)?` (${n1(100*k.p)}% w górę)`:""}, bez wyróżnionego celu`}`;
    else t=`<b>${n}: <span class="${k.dir>0?"up":"dn"}">${k.dir>0?"byczy":"niedźwiedzi"}${ok(k.p)?" "+P(k.p):""}</span></b>${z||(k.trwa===false?"Ta sesja teraz nie trwa":ok(k.cel)?`Najbliższy box w tę stronę: ${n0(k.cel)}`:"Brak boxa w tę stronę")}`;
  }
  el.innerHTML=t;el.hidden=!t;
}
const kon16=t=>String(16+Math.round(((roz(cPL,t).m-roz(cNY,t).m+1440)%1440)/60)).padStart(2,"0")+":00";   // 16:00 w Nowym Jorku po polsku
function wynik(h){
  if(h.do16!=null&&C[h.do16]){const t=C[h.do16].t;return ["ok",`doszła o ${roz(cPL,t).d!==roz(cPL,cutT+M5).d?dzien(t)+", ":""}${godz(t)}`];}
  return ["",h.koniec?`nie doszła do ${kon16(cutT)}`:"jeszcze trwa"];
}
function lista(){
  const el=$("lvli"), c=cutT!=null; if(!V){el.innerHTML='<div class="t">Boxy przed ceną</div><div class="empty">Brak danych</div>';return;}
  const B=[...S.b].sort((a,b)=>b.p-a.p), ukr=S.ile-B.length, fo=document.activeElement, fk=fo&&el.contains(fo)?fo.dataset.key:null;
  const poz=b=>{const w=c?wynik(b.H):null;return `<button type="button" class="lvi${b.cel?" cel":""}" data-key="${esc(b.key)}" aria-pressed="${b.key===SEL}"><div class="r"><span>${n0(b.mid)}</span><strong>${P(b.p)}</strong></div>
    <div>${b.up?"nad ceną":"pod ceną"}, ${Math.round(Math.abs(b.mid-S.px))} pkt${ok(b.p1h)?` · w godzinę ${P(b.p1h)}`:""}</div>${b.cel?'<div style="color:#a5b4fc">Najbliższy w stronę biasu</div>':""}<div>${esc(b.z||"")}</div>${b.uw?`<div class="uw">Przy ${esc(b.uw)}: tu cena ${b.uw.startsWith("wczoraj")?"":"trochę "}częściej przebija bez reakcji</div>`:""}${w?`<em class="${w[0]}">${esc(w[1])}</em>`:""}</button>`;};
  el.innerHTML=`<div class="lh"><span class="t">${c?`Boxy z chwili ${godz(cutT+M5)} i co było potem. Szansa jest z tamtej chwili.`:`Szansa, że cena tam dojdzie do ${esc(V.do||"22:00")}`}</span>${ukr>0&&B.length?`<span class="t">Filtry ukrywają: ${ukr}</span>`:""}</div>`
    +(B.length?`<div class="lvg">${B.map(poz).join("")}</div>`:`<div class="empty">${S.ile?`Filtry ukrywają wszystkie boxy (${S.ile}). Zmień szansę nad wykresem.`:c?"W tej chwili żaden box nie stał przed ceną.":esc(!C.length?"Brak świec NQ.":V.pusto||"Teraz żaden level nie ma wystarczającej szansy.")}</div>`)
    +(!c&&C.length&&V.pierwszy?`<p class="lvn">${esc(V.pierwszy)}</p>`:"");
  if(fk){const n=[...el.querySelectorAll(".lvi")].find(x=>x.dataset.key===fk);if(n)n.focus({preventScroll:true});}
}
function teraz(){
  const d=$("lvnow"), b=d.querySelector(".nb"), s=d.querySelector("summary"); b.innerHTML=window.nqNow?window.nqNow(D&&D.teraz,1):"";
  const h=b.querySelector("h3"), t=b.querySelector(".t"), i=t?t.textContent.indexOf("świece do"):-1;
  s.querySelector("b").textContent=h?h.textContent:"Co się teraz dzieje"; s.querySelector("span").textContent=i>=0?t.textContent.slice(i):h?"":"czekam na komentarz";
}
function jak(){
  const a=V&&V.jak||[], T=V&&V.tab&&V.tab.kol&&V.tab.w?V.tab:null;
  $("lvhow").querySelector(".lvjak").innerHTML=`<ul class="nl">${a.map(x=>`<li>${esc(x)}</li>`).join("")}<li>Dotknięty box może mieć bąbel. Liczba mówi, ile razy większy od średniej był wolumen świecy, która weszła w box. Zielony to przewaga kupujących, czerwony sprzedających. To szacunek.</li><li>Wykres przesuwasz, ciągnąc w bok. Przybliżasz kółkiem albo dwoma palcami. Na klawiaturze działają strzałki, plus, minus i zero, a Shift ze strzałką przesuwa celownik.</li></ul>`
    +(T?`<div><div class="t">${esc(T.tytul)}</div><table><thead><tr>${T.kol.map(c=>`<th>${esc(c)}</th>`).join("")}</tr></thead><tbody>${T.w.map(r=>`<tr>${r.map(c=>`<td>${esc(c)}</td>`).join("")}</tr>`).join("")}</tbody></table><p class="lvn">${esc(T.opis||"")}</p></div>`:"");
}
function kontrolki(){
  G.querySelectorAll("[data-k]").forEach(b=>b.setAttribute("aria-pressed",U[b.dataset.k]===+b.dataset.v)); G.querySelectorAll("[data-t]").forEach(b=>b.setAttribute("aria-pressed",U[b.dataset.t]));
  const r=$("lvrg"), i=cut(); $("lvrw").hidden=$("lvlive").hidden=!jest; if(jest){r.max=last();r.value=i;r.setAttribute("aria-valuetext",cutT==null?"Na żywo":`${dzien(cutT+M5)}, ${godz(cutT+M5)}`);}
  // czemu przełącznik może teraz nic nie zmieniać
  const br=[], tu=cutT==null||dzis(), k=kier(), g=V&&V.gamma||{};
  if(!S.ile) br.push(cutT==null?"Teraz nie ma boxów przed ceną, więc ich liczba zadziała po otwarciu rynku. Szansa działa na boxy z historii.":"W tej chwili nie było boxów przed ceną.");
  if(!tu) br.push("Expected move, gamma i bias dotyczą dzisiaj, więc przy tym dniu ich nie rysuję.");
  else if(!k) br.push("Bias wróci na wykres razem z rynkiem.");
  $("lvpod").textContent=C.length?br.join(" "):"";$("lvuwg").textContent=cutT==null&&V&&V.uwaga||"";$("lvuwg").hidden=!$("lvuwg").textContent;
  const wyl=(t,x)=>{const b=G.querySelector(`[data-t="${t}"]`);b.disabled=x;};
  wyl("em",!tu||!ok(V&&V.em));wyl("g",!tu||![g.call,g.put,g.flip].some(ok));wyl("k",!tu||!k);
  G.querySelectorAll('[data-k="n"]').forEach(b=>b.disabled=!S.ile);
  $("lvm5").disabled=i<=0;$("lvp5").disabled=$("lvlive").disabled=cutT==null; box.classList.toggle("cof",cutT!=null);
}
function wszystko(){
  if(!D||document.body.dataset.view!=="lev") return; wczytaj(); S=stojace(); if(SEL&&!S.b.some(b=>b.key===SEL)) SEL=null;
  kontrolki();panel();lista();
  $("lvuw").textContent=`Procent to szansa, że cena dojdzie do boxa do ${cutT==null?V&&V.do||"22:00":kon16(cutT)}, także po końcu sesji. To nie jest szansa na kierunek.${HI?" Pusta ramka z kresek to box, do którego cena nie doszła.":""}`;
  cv.setAttribute("aria-label",C.length?`Wykres NQ, świece 5 minut. ${cutT!=null?`Cofnięto do ${dzien(cutT+M5)}, ${godz(cutT+M5)}. `:""}Cena ${n0(S.px)}. Boxy przed ceną: ${S.b.map(b=>`${n0(b.mid)}, ${P(b.p)}`).join("; ")||"brak"}. Strzałki przesuwają, plus i minus przybliżają, zero resetuje.`:"Wykres NQ, brak danych");
  rez=innerWidth<=620?(cutT!=null?28:0):34+$("lvpan").offsetHeight;plan();
}
const calosc=()=>{if(!D)return;teraz();wszystko();jak();};

// ---------- obsługa ----------
function zoom(f,px){
  if(!C.length||!W) return false; trzymaj(); const n=Math.min(40,Math.max(bwMin(),bw*f)); if(Math.abs(n-bw)<1e-6) return false;
  if(px==null&&vR==null) bw=n; else {if(px==null)px=pw()/2;const i=prawa()-(pw()-px)/bw;bw=n;vR=i+(pw()-px)/bw;}
  trzymaj();plan();return true;
}
const przesun=dx=>{if(!C.length||!bw)return;vR=prawa()-dx/bw;trzymaj();plan();};
function cofnij(i){if(!jest)return;i=Math.max(0,Math.min(last(),i));cutT=i>=last()?null:C[i].t;vR=null;X=null;wszystko();}
const powiedz=()=>{$("lvsr").textContent=cutT==null?"Na żywo":`Cofnięto do ${dzien(cutT+M5)}, ${godz(cutT+M5)}`;};
G.addEventListener("click",e=>{
  const b=e.target.closest("button");if(!b)return;
  if(b.dataset.k){U[b.dataset.k]=+b.dataset.v;zapisz();wszystko();}
  else if(b.dataset.t){U[b.dataset.t]=!U[b.dataset.t];zapisz();wszystko();}
  else if(b.dataset.key){SEL=SEL===b.dataset.key?null:b.dataset.key;G.querySelectorAll(".lvi").forEach(x=>x.setAttribute("aria-pressed",x.dataset.key===SEL));
    if(SEL){if(LY&&LY.x(LY.ci+10)>LY.PW)vR=null;const r=cv.getBoundingClientRect();if(r.top<0||r.bottom>innerHeight+100)box.scrollIntoView({block:"start",behavior:matchMedia("(prefers-reduced-motion:reduce)").matches?"auto":"smooth"});}plan();}
});
$("lvzp").onclick=()=>zoom(1.35);$("lvzm").onclick=()=>zoom(1/1.35);$("lvz0").onclick=()=>{vR=null;bw=null;X=null;plan();};
$("lvm5").onclick=()=>{cofnij(cut()-1);powiedz();};$("lvp5").onclick=()=>{cofnij(cut()+1);powiedz();if(cutT==null)$("lvm5").focus({preventScroll:true});};$("lvlive").onclick=()=>{cofnij(last());powiedz();$("lvm5").focus({preventScroll:true});};
let sq=0;$("lvrg").addEventListener("input",()=>{if(!sq)sq=requestAnimationFrame(()=>{sq=0;cofnij(+$("lvrg").value);});});
let kz=-1e9;cv.addEventListener("wheel",e=>{
  const b=cv.getBoundingClientRect(),m=e.deltaMode===1?16:1;
  if(Math.abs(e.deltaX)>Math.abs(e.deltaY)){e.preventDefault();przesun(-e.deltaX*m);return;}
  if(zoom(Math.exp(-Math.max(-120,Math.min(120,e.deltaY*m))*.0016),Math.min(pw(),e.clientX-b.left))) kz=e.timeStamp;
  if(e.timeStamp-kz<500){kz=Math.max(kz,e.timeStamp);e.preventDefault();}   // na końcu skali, po chwili przerwy, strona znów się przewija
},{passive:false});
const pt=new Map();let ruch=false,bylo2=false,x0=0;
const gdzie=e=>{const b=cv.getBoundingClientRect();return {x:e.clientX-b.left,y:e.clientY-b.top};};
cv.addEventListener("pointerdown",e=>{if(e.button)return;const p=gdzie(e);pt.set(e.pointerId,p);try{cv.setPointerCapture(e.pointerId);}catch(_){}if(pt.size===1){ruch=bylo2=false;x0=p.x;}else bylo2=true;});
cv.addEventListener("pointermove",e=>{
  const p=gdzie(e),s=pt.get(e.pointerId);
  if(!s){if(e.pointerType!=="touch"){X=p;plan();}return;}
  if(pt.size>=2){const [a,b]=[...pt.values()],d0=Math.hypot(a.x-b.x,a.y-b.y),m0=(a.x+b.x)/2;pt.set(e.pointerId,p);const [c,d]=[...pt.values()],d1=Math.hypot(c.x-d.x,c.y-d.y),m1=(c.x+d.x)/2;X=null;if(d0>8&&d1>8)zoom(d1/d0,m0);przesun(m1-m0);return;}
  if(!ruch&&Math.abs(p.x-x0)>5){ruch=true;cv.classList.add("ch");}
  if(ruch)przesun(p.x-s.x);pt.set(e.pointerId,p);if(e.pointerType!=="touch"){X=p;plan();}else if(ruch)X=null;
});
const koniec=e=>{const byl=pt.delete(e.pointerId);if(!pt.size)cv.classList.remove("ch");
  if(byl&&e.type==="pointerup"&&e.pointerType==="touch"&&!ruch&&!bylo2){const p=gdzie(e);X=X&&Math.abs(X.x-p.x)<14&&Math.abs(X.y-p.y)<22?null:p;plan();}};
cv.addEventListener("pointerup",koniec);cv.addEventListener("pointercancel",koniec);
cv.addEventListener("pointerleave",e=>{if(e.pointerType!=="touch"&&!pt.size){X=null;plan();}});
cv.addEventListener("keydown",e=>{
  const k=e.key;if(e.ctrlKey||e.metaKey||e.altKey||!C.length||!LY)return;
  if(e.shiftKey&&(k==="ArrowLeft"||k==="ArrowRight")){const i=X?Math.round(LY.R-(LY.PW-X.x)/bw)+(k==="ArrowLeft"?-1:1):LY.ci,j=Math.max(0,Math.min(LY.ci,i)),b=C[j];let xx=LY.x(j);if(xx<4||xx>LY.PW-4){vR=j+pw()/bw/2;trzymaj();xx=pw()-(vR-j)*bw;}X={x:xx,y:LY.y(b.c)};plan();$("lvsr").textContent=`${godz(b.t)}: otwarcie ${n0(b.o)}, high ${n0(b.h)}, low ${n0(b.l)}, zamknięcie ${n0(b.c)}`;}
  else if(k==="ArrowLeft")przesun(60);else if(k==="ArrowRight")przesun(-60);else if(k==="+"||k==="=")zoom(1.25);else if(k==="-")zoom(.8);
  else if(k==="0"||k==="Home")$("lvz0").onclick();else if(k==="Escape"){X=null;plan();}else return;
  e.preventDefault();
});
addEventListener("widok",()=>{if(document.body.dataset.view==="lev")calosc();});
let w0=0;new ResizeObserver(()=>{const w=cv.clientWidth;if(w&&w!==w0){w0=w;vR=null;bw=null;X=null;wszystko();}}).observe(cv);
if(document.fonts&&document.fonts.ready)document.fonts.ready.then(plan);
const base=window.render;
window.render=function(){base();if(document.body.dataset.view==="lev")calosc();};
setInterval(()=>{if(D)teraz();},60000);
calosc();
})();
