// music.js - odtwarzacz w lewym dolnym rogu. Kolejne piosenki: dopisz wpis do SONGS (plik mp3 i zdjecie w repo).
(function(){
const SONGS=[{src:"pirate.mp3",img:"pirate.jpg",title:"Pirate",by:"PureSnow",from:11}],KEY="nq-music";
let S={vol:35,off:false};try{S=Object.assign(S,JSON.parse(localStorage.getItem(KEY)||"{}"));}catch(e){}
const save=()=>{try{localStorage.setItem(KEY,JSON.stringify(S));}catch(e){}};
const css=document.createElement("style");css.textContent=`
#mus{position:fixed;left:16px;bottom:16px;z-index:50;display:flex;gap:14px;align-items:center;width:min(390px,calc(100vw - 32px));padding:12px;background:#14161a;border:1px solid #30343c;border-radius:16px;box-shadow:0 12px 40px rgba(0,0,0,.55);font:14px/1.35 var(--sf)}
#mus img{width:104px;height:104px;flex:none;border-radius:9px;object-fit:cover;display:block}
#mus .i{flex:1;min-width:0}#mus b{display:block;font-weight:600;font-size:16px;padding-right:28px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}#mus small{display:block;color:var(--mut);font-size:13px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#mus button,#musp{border:0;background:none;color:#fff;cursor:pointer;padding:0;display:grid;place-items:center}
#mus .k{display:flex;align-items:center;gap:6px;margin-top:4px}#mus .k button{width:36px;height:36px;border-radius:50%;flex:none}#mus .k .pl{width:38px;height:38px;background:#fff;color:#0a0b0d}#mus svg,#musp svg{width:20px;height:20px;fill:currentColor}
#mus .x{position:absolute;right:6px;top:6px;width:32px;height:32px;color:var(--mut)}
#mus label{display:flex;align-items:center;gap:6px;flex:1;min-width:0;color:var(--mut);margin-left:4px}#mus label svg{flex:none;width:18px;height:18px}
#mus input{-webkit-appearance:none;appearance:none;width:100%;min-width:0;height:20px;margin:0;background:none;cursor:pointer;--p:0%}
#mus input::-webkit-slider-runnable-track{height:4px;border-radius:4px;background:linear-gradient(90deg,#f3f4f6 var(--p),#3a3f49 var(--p))}
#mus input::-moz-range-track{height:4px;border-radius:4px;background:linear-gradient(90deg,#f3f4f6 var(--p),#3a3f49 var(--p))}
#mus input::-webkit-slider-thumb{-webkit-appearance:none;width:12px;height:12px;margin-top:-4px;border-radius:50%;background:#fff}#mus input::-moz-range-thumb{width:12px;height:12px;border:0;border-radius:50%;background:#fff}
#musp{position:fixed;left:16px;bottom:16px;z-index:50;width:48px;height:48px;border-radius:50%;background:#fff;color:#0a0b0d;box-shadow:0 8px 28px rgba(0,0,0,.5)}
#mus button:focus-visible,#mus input:focus-visible,#musp:focus-visible{outline:2px solid var(--acc);outline-offset:2px}#mus[hidden],#musp[hidden],#mus [hidden]{display:none}.wrap{padding-bottom:170px!important}#histc{overflow-x:auto}`;
document.head.appendChild(css);
const ic=d=>`<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${d}"/></svg>`,PLAY=ic("M7 4v16l13-8z"),PAUSE=ic("M6 4h4v16H6zM14 4h4v16h-4z");
const box=document.createElement("div");box.id="mus";box.setAttribute("role","region");box.setAttribute("aria-label","Muzyka");
box.innerHTML=`<img alt=""><div class="i"><b></b><small></small><input class="sk" type="range" min="0" max="1000" value="0" aria-label="Miejsce w piosence"><div class="k"><button class="pr" aria-label="Od początku">${ic("M6 5h2v14H6zM20 5v14L9 12z")}</button><button class="pl" aria-label="Odtwórz">${PLAY}</button><button class="nx" aria-label="Następna piosenka">${ic("M16 5h2v14h-2zM4 5v14l11-7z")}</button><label>${ic("M4 9v6h4l5 4V5L8 9zM16 8a5 5 0 0 1 0 8z")}<input class="vo" type="range" min="0" max="100" aria-label="Głośność"></label></div></div><button class="x" aria-label="Wyłącz i schowaj muzykę">${ic("M6 11h12v2H6z")}</button>`;
const pill=document.createElement("button");pill.id="musp";pill.setAttribute("aria-label","Włącz muzykę");pill.innerHTML=ic("M9 17.5a3 3 0 1 1-2-2.8V5l12-2v11.5a3 3 0 1 1-2-2.8V7.4L9 9z");
document.body.append(box,pill);
const q=s=>box.querySelector(s),vol=q(".vo"),sk=q(".sk"),A=new Audio();let n=0,want=false,wait=false,drag=false,err=false;
const fill=(e,p)=>e.style.setProperty("--p",p+"%"),now=()=>SONGS[n];
const show=()=>{box.hidden=S.off;pill.hidden=!S.off;};
const setVol=()=>{vol.value=S.vol;fill(vol,S.vol);A.volume=Math.pow(S.vol/100,1.6);};
const start=()=>{try{A.currentTime=now().from||0;}catch(e){}};
function load(i){n=(i+SONGS.length)%SONGS.length;err=false;const s=now();q("img").src=s.img;q("b").textContent=s.title;q("small").textContent=s.by;A.preload="auto";A.src=s.src+"#t="+(s.from||0);}
A.addEventListener("loadedmetadata",()=>{if(A.currentTime<(now().from||0))start();});
A.addEventListener("error",()=>{err=true;q("small").textContent="Nie udało się wczytać piosenki";});
function play(){want=true;if(err)load(n);A.muted=false;setVol();const p=A.play();if(p)p.catch(e=>{if(e.name==="NotAllowedError")arm();});}
// bez klikniecia przegladarka nie pusci dzwieku: wtedy rusza przy pierwszym kliknieciu
function arm(){if(wait)return;wait=true;q("small").textContent="Kliknij gdziekolwiek, żeby włączyć";const go=e=>{if(!e.isTrusted)return;["pointerup","keydown"].forEach(x=>removeEventListener(x,go,true));wait=false;q("small").textContent=now().by;if(!S.off&&!box.contains(e.target))play();};["pointerup","keydown"].forEach(x=>addEventListener(x,go,true));}
// Safari: pierwsze dotkniecie na logowaniu odblokowuje dzwiek, zeby zagralo zaraz po "Wejdz"
function prime(){const go=()=>{["pointerup","keydown"].forEach(x=>removeEventListener(x,go,true));if(want)return;A.muted=true;const p=A.play();if(p)p.then(()=>{if(!want){A.pause();start();}A.muted=false;}).catch(()=>{A.muted=false;});};["pointerup","keydown"].forEach(x=>addEventListener(x,go,true));}
const ui=()=>{const on=!A.paused&&want;q(".pl").innerHTML=on?PAUSE:PLAY;q(".pl").setAttribute("aria-label",on?"Zatrzymaj":"Odtwórz");};
["play","pause","playing"].forEach(e=>A.addEventListener(e,ui));
A.addEventListener("ended",()=>{if(SONGS.length>1)load(n+1);else start();play();});
A.addEventListener("timeupdate",()=>{if(drag||!A.duration)return;const p=100*A.currentTime/A.duration;sk.value=p*10;fill(sk,p);});
sk.oninput=()=>{drag=true;fill(sk,sk.value/10);};sk.onchange=()=>{drag=false;if(A.duration)A.currentTime=A.duration*sk.value/1000;};
vol.oninput=()=>{S.vol=+vol.value;save();setVol();};
q(".pl").onclick=()=>{if(!A.paused&&want){want=false;A.pause();}else play();};
q(".pr").onclick=()=>{if(SONGS.length>1&&A.currentTime<(now().from||0)+4)load(n-1);else start();play();};
q(".nx").onclick=()=>{load(n+1);play();};q(".nx").hidden=SONGS.length<2;
q(".x").onclick=()=>{S.off=true;save();want=false;A.pause();show();};
pill.onclick=()=>{S.off=false;save();show();play();};
window.nqMusic=()=>{if(!S.off)play();};
setVol();show();load(0);
if(!document.documentElement.classList.contains("gate"))nqMusic();else if(!S.off)prime(); // na logowaniu tylko sie wczytuje, gra po "Wejdz"
})();
