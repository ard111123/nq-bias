// login.js - ekran wejscia na kod. Sa tu tylko skroty kodow; usun linijke z H, zeby kod przestal dzialac.
(function(){
const H=[
"d9aadcf9fb589d175aa51716dc5d07dcf392759b",
"01cccef222549ed31178722993665d87585be99d",
"93e52ad8652fb663f547fe03684098c83c06367e",
"0d14fc7ca45693952a3a5c7303ee4f45f4af56c6",
"7d2c93947a6ca7dc6ba593da4e7f7665acae3eaf",
"9059204412caad56d206f84f308ea6da2a70e665",
"e7b6b8c0fb44caa35707cb6d2de5480bdb512fa8",
"558d0a354b040cb2352b8d4865e122c79d57de7e",
"caf773f969819245f218c9d884567c052f4a5099",
"d71255057311d2894dedd56f636507f6221b676f"
];
const K="nq-key",R=document.documentElement;
const get=s=>{try{return s.getItem(K)||"";}catch(e){return "";}},put=(s,v)=>{try{v?s.setItem(K,v):s.removeItem(K);}catch(e){}};
const ok=v=>H.includes(v);
const out=()=>{put(localStorage,"");put(sessionStorage,"");location.reload();};
document.addEventListener("DOMContentLoaded",()=>{const f=document.querySelector("footer");if(!f)return;const b=document.createElement("button");b.id="gout";b.textContent="Wyloguj";b.onclick=out;f.after(b);});
const st=document.createElement("style");st.textContent=`
#gout{margin:14px 0 0;padding:10px 0;border:0;background:none;color:var(--mut);font:500 13px var(--sf);text-decoration:underline;text-underline-offset:3px;cursor:pointer}
html.gate,html.gate body{overflow:hidden;background:#0a0b0d}html.gate body>*:not(#gate){visibility:hidden}
#gate{position:fixed;inset:0;z-index:999;color:var(--tx);font:15px/1.5 var(--sf)}
#gate canvas{position:absolute;inset:0;width:100%;height:100%}
#gate form{position:absolute;left:clamp(24px,8vw,120px);top:50%;transform:translateY(-50%);width:min(380px,calc(100vw - 48px));transition:opacity .35s,transform .35s}
#gate h1{font:600 clamp(40px,7vw,64px)/1 var(--sf);letter-spacing:-.045em;margin:0 0 14px}
#gate p{margin:0 0 30px;color:var(--mut);font-size:16px}
#gate label.t1{display:block;font:500 13.5px var(--sf);margin-bottom:8px}
#gate input[type=text]{width:100%;height:56px;padding:0 18px;border:1px solid #3a3f49;border-radius:14px;background:#14161a;color:#fff;font:500 20px var(--mf);letter-spacing:.06em;text-transform:uppercase}
#gate input[type=text]::placeholder{color:#7b818c}
#gate .er{min-height:22px;margin:8px 0 4px;color:#fb7185;font-size:14px}
#gate .rm{display:flex;align-items:center;gap:10px;min-height:44px;cursor:pointer}#gate .rm input{width:20px;height:20px;accent-color:#22c55e;margin:0}
#gate .go{width:100%;height:56px;margin-top:10px;border:0;border-radius:14px;background:#f3f4f6;color:#0a0b0d;font:600 17px var(--sf);cursor:pointer}#gate .go:hover{background:#fff}#gate .go:disabled{opacity:.6}
#gate .no{display:block;margin:14px 0 0;padding:10px 0;border:0;background:none;color:var(--mut);font:500 14px var(--sf);text-decoration:underline;text-underline-offset:3px;cursor:pointer}
#gate :focus-visible{outline:2px solid #22c55e;outline-offset:3px}
#gate.go1 form{opacity:0;transform:translateY(-50%) translateX(-40px);pointer-events:none}
#gate.bad form{animation:gsh .35s}@keyframes gsh{25%{margin-left:-8px}50%{margin-left:8px}75%{margin-left:-4px}}
@media(prefers-reduced-motion:reduce){#gate.bad form{animation:none}}`;
document.head.appendChild(st);
if(ok(get(sessionStorage)))return; // odswiezenie w tej samej karcie: bez ekranu
R.classList.add("gate");
const known=ok(get(localStorage));
async function hash(c){const e=new TextEncoder(),k=await crypto.subtle.importKey("raw",e.encode(c.toUpperCase().replace(/[^A-Z0-9]/g,"")),"PBKDF2",false,["deriveBits"]);
  const b=await crypto.subtle.deriveBits({name:"PBKDF2",hash:"SHA-256",salt:e.encode("nq-bias-2026"),iterations:200000},k,256);
  return [...new Uint8Array(b)].map(x=>x.toString(16).padStart(2,"0")).join("").slice(0,40);}
document.addEventListener("DOMContentLoaded",()=>{
  const g=document.createElement("div");g.id="gate";g.setAttribute("role","dialog");g.setAttribute("aria-modal","true");g.setAttribute("aria-label","Logowanie");
  g.innerHTML='<canvas aria-hidden="true"></canvas><form autocomplete="off"><h1>Session Bias</h1>'+(known
    ?'<p>Witaj z powrotem. Pamiętam Cię na tym urządzeniu.</p><button class="go">Wejdź</button><button type="button" class="no">Użyj innego kodu</button>'
    :'<p>Wpisz swój kod, żeby wejść.</p><label class="t1" for="gk">Kod dostępu</label><input id="gk" type="text" placeholder="NQ-XXXX-XXXX" maxlength="16" autocapitalize="characters" spellcheck="false" aria-describedby="ge"><div class="er" id="ge" role="alert"></div><label class="rm"><input type="checkbox" checked>Zapamiętaj mnie</label><button class="go">Wejdź</button>')+'</form>';
  document.body.append(g);
  const q=s=>g.querySelector(s),form=q("form"),inp=q("#gk"),btn=q(".go");(inp||btn).focus({preventScroll:true});
  if(known)q(".no").onclick=out;let pk="",ph="";const cl=v=>v.toUpperCase().replace(/[^A-Z0-9]/g,""); // kod sprawdzany juz przy wpisywaniu, zeby po "Wejdz" telefon od razu puscil dzwiek
  if(inp)inp.addEventListener("input",async()=>{const v=cl(inp.value);if(v.length<10||v===pk)return;try{const h=await hash(v);if(cl(inp.value)===v){pk=v;ph=h;}}catch(x){}});
  form.onsubmit=async e=>{e.preventDefault();if(btn.disabled)return;
    if(!known){btn.disabled=true;g.classList.remove("bad");let h="";try{h=pk&&pk===cl(inp.value)?ph:await hash(inp.value);}catch(x){}
      if(!ok(h)){btn.disabled=false;q(".er").textContent=inp.value.trim()?"Ten kod nie działa. Sprawdź, czy nie ma literówki.":"Najpierw wpisz kod.";void g.offsetWidth;g.classList.add("bad");inp.focus();return;}
      put(sessionStorage,h);if(q(".rm input").checked)put(localStorage,h);}
    else{btn.disabled=true;put(sessionStorage,get(localStorage));}
    if(window.nqMusic)window.nqMusic();if(inp)inp.blur();
    enter();};
  // --- swiece w tle i animacja wejscia ---
  const cv=q("canvas"),x=cv.getContext("2d"),calm=matchMedia("(prefers-reduced-motion:reduce)").matches;
  let W=0,Ht=0,off=0,t0=0,last=0,mid=0,C=[],open=false;const CW=26,UP="#14532d",DN="#6b1330";
  const size=()=>{const d=Math.min(2,devicePixelRatio||1);W=innerWidth;Ht=innerHeight;cv.width=W*d;cv.height=Ht*d;x.setTransform(d,0,0,d,0,0);fill();if(calm)draw(0,0);};
  let price=0;const add=b=>{const o=price,c=o+(Math.random()-.5+b)*46;price=c;C.push({o,c,h:Math.max(o,c)+Math.random()*20,l:Math.min(o,c)-Math.random()*20});};
  const fill=()=>{while(C.length<W/CW+4)add(.03);};
  const ez=p=>{p=Math.min(1,Math.max(0,p));return p<.5?4*p*p*p:1-Math.pow(-2*p+2,3)/2;};
  function draw(dt,T){
    const run=t0?Math.min(1,T/.9):0,sp=calm?0:16+run*run*2300;off+=sp*dt;
    while(off>=CW){off-=CW;C.shift();add(t0?.32:.03);}
    const n=C.length,see=C.slice(-Math.ceil(W/CW)),avg=see.reduce((a,k)=>a+k.c,0)/see.length;mid+=(avg-mid)*Math.min(1,dt*(t0?9:2)||1);
    x.globalAlpha=1;x.fillStyle="#0a0b0d";x.fillRect(0,0,W,Ht);
    const y=v=>Ht*(W<620?.86-.36*run:.5)-(v-mid)*(1+run*.25);
    for(let i=0;i<n;i++){const k=C[i],px=W-(n-i-1)*CW-off+CW,up=k.c>=k.o;
      const a=.30+.7*Math.pow(Math.max(0,px/W),2.2);x.globalAlpha=Math.min(1,a+run*.6);x.fillStyle=up?UP:DN;
      x.fillRect(px+7,y(k.h),2,y(k.l)-y(k.h));const a1=y(Math.max(k.o,k.c));x.fillRect(px,a1,16,Math.max(2,y(Math.min(k.o,k.c))-a1));}
    x.globalAlpha=1;
    if(t0&&T>.95){const N=W<620?7:14,w=W/N;
      for(let i=0;i<N;i++){const d=i/N*.3+(i*7%5)*.018,a=ez((T-.95-d)/.5),b=ez((T-1.95-d)/.6),top=Ht*(1-a),bot=Ht*(1-b),X=Math.floor(i*w),X2=Math.ceil((i+1)*w);
        if(b>0)x.clearRect(X,0,X2-X,Ht);
        if(bot>top){x.fillStyle=[3,8,11].includes(i)?DN:UP;x.globalAlpha=1;x.fillRect(X,top,X2-X,bot-top);x.fillStyle="rgba(10,11,13,"+(.10+(i%3)*.10)+")";x.fillRect(X,top,X2-X,bot-top);}
        if(a>0&&a<1){x.fillStyle="#3f7a57";x.fillRect(X+w/2-1,top-60,2,60);}
      }}
  }
  const unlock=()=>{if(open)return;open=true;R.classList.remove("gate");scrollTo(0,0);};
  const end=()=>{unlock();removeEventListener("resize",size);g.remove();};
  function enter(){g.classList.add("go1");
    if(calm){g.style.transition="opacity .4s";unlock();g.style.opacity=0;setTimeout(end,420);return;}
    t0=performance.now();setTimeout(end,4500);}
  function loop(now){if(!g.isConnected)return;const dt=Math.min(.05,(now-last)/1000||0);last=now;const T=t0?(now-t0)/1000:0;
    if(T>1.9)unlock();if(T>2.98)return end();draw(dt,T);requestAnimationFrame(loop);}
  addEventListener("resize",size);size();if(!calm)requestAnimationFrame(loop);
});
})();
