// music.js — odtwarzacz w lewym dolnym rogu (YouTube). Piosenki: dopisz id filmów do SONGS.
(function(){
const SONGS=["BVp0-pdBy0A"], KEY="nq-music", FROM={"BVp0-pdBy0A":11}; // FROM: od ktorej sekundy
const T=new URLSearchParams(location.search).get("song");if(/^[\w-]{11}$/.test(T||""))SONGS[0]=T; // ?song=id do testów
const MIX="RD"+SONGS[0];
let S={vol:35,off:false};try{S=Object.assign(S,JSON.parse(localStorage.getItem(KEY)||"{}"));}catch(e){}
const save=()=>{try{localStorage.setItem(KEY,JSON.stringify(S));}catch(e){}};
const css=document.createElement("style");css.textContent=`
#mus{position:fixed;left:16px;bottom:16px;z-index:50;display:flex;width:min(430px,calc(100vw - 32px));background:#14161a;border:1px solid #30343c;border-radius:14px;overflow:hidden;box-shadow:0 12px 40px rgba(0,0,0,.55);font:14px/1.35 var(--sf)}
#mus .v{width:200px;height:200px;flex:none;background:#000}#mus iframe{display:block;width:200px;height:200px;border:0}
#mus .i{flex:1;min-width:0;padding:14px;display:flex;flex-direction:column}
#mus b{font-weight:600;font-size:15.5px;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;padding-right:28px}#mus small{color:var(--mut);font-size:13px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#mus .p{height:4px;border-radius:4px;background:#30343c;margin:auto 0 0}#mus .p i{display:block;height:100%;width:0;background:#fff;border-radius:4px}
#mus .k{display:flex;justify-content:center;align-items:center;gap:10px;margin:8px 0}
#mus button,#musp{border:0;background:none;color:#fff;cursor:pointer;padding:0;display:grid;place-items:center}
#mus .k button{width:38px;height:38px;border-radius:50%;flex:none}#mus .k .pl{width:44px;height:44px;background:#fff;color:#0a0b0d}#mus svg,#musp svg{width:20px;height:20px;fill:currentColor}
#mus .x{position:absolute;right:6px;top:6px;width:32px;height:32px;color:var(--mut)}
#mus label{display:flex;align-items:center;gap:8px;color:var(--mut)}#mus input{flex:1;min-width:0;accent-color:#fff;height:22px}
#musp{position:fixed;left:16px;bottom:16px;z-index:50;width:48px;height:48px;border-radius:50%;background:#fff;color:#0a0b0d;box-shadow:0 8px 28px rgba(0,0,0,.5)}
#mus button:focus-visible,#musp:focus-visible{outline:2px solid var(--acc);outline-offset:2px}#mus[hidden],#musp[hidden]{display:none}.wrap{padding-bottom:240px!important}#histc{overflow-x:auto}@media(max-width:620px){#mus .k{gap:2px}}`;
document.head.appendChild(css);
const ic=d=>`<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${d}"/></svg>`,PLAY=ic("M7 4v16l13-8z"),PAUSE=ic("M6 4h4v16H6zM14 4h4v16h-4z");
const box=document.createElement("div");box.id="mus";box.setAttribute("role","region");box.setAttribute("aria-label","Muzyka");
box.innerHTML=`<div class="v"><div id="musv"></div></div><div class="i"><b>Pirate</b><small>noimpurity</small><div class="p"><i></i></div><div class="k"><button class="pr" aria-label="Od początku lub poprzednia">${ic("M6 5h2v14H6zM20 5v14L9 12z")}</button><button class="pl" aria-label="Odtwórz">${PLAY}</button><button class="nx" aria-label="Następna piosenka">${ic("M16 5h2v14h-2zM4 5v14l11-7z")}</button></div><label>${ic("M4 9v6h4l5 4V5L8 9zM16 8a5 5 0 0 1 0 8z")}<input type="range" min="0" max="100" aria-label="Głośność"></label></div><button class="x" aria-label="Wyłącz i schowaj muzykę">${ic("M6 11h12v2H6z")}</button>`;
const pill=document.createElement("button");pill.id="musp";pill.setAttribute("aria-label","Włącz muzykę");pill.innerHTML=ic("M9 17.5a3 3 0 1 1-2-2.8V5l12-2v11.5a3 3 0 1 1-2-2.8V7.4L9 9z");
document.body.append(box,pill);
const q=s=>box.querySelector(s),vol=q("input");vol.value=S.vol;
let P=null,rdy=false,n=0,mix=false,wait=false,want=false,bad=false,skips=0,pre=false,tried=false;const t0=()=>mix?0:FROM[SONGS[n]]||0;
const show=()=>{box.hidden=S.off;pill.hidden=!S.off;};
const info=t=>{q("small").textContent=t;};
function play(){want=true;pre=false;if(rdy){P.setVolume(S.vol);P.unMute();P.playVideo();}else make();}
// przeglądarka blokuje dźwięk do pierwszego kliknięcia na stronie
function arm(){if(wait)return;wait=true;if(!tried&&!bad){tried=pre=true;P.mute();P.playVideo();}if(!bad)info("Kliknij gdziekolwiek, żeby włączyć");const go=e=>{if(!e.isTrusted)return;["pointerup","keydown"].forEach(x=>removeEventListener(x,go,true));wait=false;if(!S.off&&!box.contains(e.target))play();};["pointerup","keydown"].forEach(x=>addEventListener(x,go,true));}
function make(){if(P||document.getElementById("ytapi"))return;const s=document.createElement("script");s.id="ytapi";s.src="https://www.youtube.com/iframe_api";s.onerror=()=>info("YouTube jest zablokowany");document.head.appendChild(s);}
window.onYouTubeIframeAPIReady=function(){P=new YT.Player("musv",{width:200,height:200,videoId:SONGS[0],playerVars:{start:t0(),playsinline:1,controls:0,rel:0},events:{
  onReady(){rdy=true;P.setVolume(S.vol);if(want){P.playVideo();setTimeout(()=>{if(![1,3].includes(P.getPlayerState()))arm();},1500);}else if(!bad){tried=pre=true;P.mute();P.playVideo();}},
  onAutoplayBlocked:arm,
  onStateChange(e){if(pre){if(e.data===1){P.pauseVideo();P.seekTo(t0(),true);}return;}const on=e.data===1;q(".pl").innerHTML=on||e.data===3?PAUSE:PLAY;q(".pl").setAttribute("aria-label",on?"Zatrzymaj":"Odtwórz");
    if(on){bad=false;skips=0;const d=P.getVideoData()||{};if(d.title)q("b").textContent=d.title;info((d.author||"YouTube").replace(/ - Topic$/,""));}
    if(e.data===0&&!mix)next();},
  onError(e){bad=true;if(mix&&skips++<6)return setTimeout(()=>P.nextVideo(),700);info(e.data===101||e.data===150||e.data===100?"Niedostępne w Twoim kraju":"YouTube nie może tego odtworzyć");}}});};
function next(){if(!rdy)return play();want=true;if(mix)return P.nextVideo();if(n+1<SONGS.length)return P.loadVideoById(SONGS[++n],t0());mix=true;info("Szukam następnej…");P.loadPlaylist({list:MIX,listType:"playlist",index:1});
  setTimeout(()=>{if(mix&&(P.getPlaylist()||[]).length<2&&![1,2,3].includes(P.getPlayerState())){mix=false;bad=true;P.cueVideoById(SONGS[n],t0());info("Brak następnej piosenki");}},7000);}
function prev(){if(!rdy)return;if(P.getCurrentTime()>t0()+4)return P.seekTo(t0(),true);if(mix&&P.getPlaylistIndex()>1)return P.previousVideo();mix=false;n=Math.max(0,n-1);P.loadVideoById(SONGS[n],t0());}
q(".pl").onclick=()=>{if(rdy&&P.getPlayerState()===1){want=false;P.pauseVideo();}else play();};
q(".nx").onclick=next;q(".pr").onclick=prev;
vol.oninput=()=>{S.vol=+vol.value;save();if(rdy){P.unMute();P.setVolume(S.vol);}};
q(".x").onclick=()=>{S.off=true;save();want=false;if(rdy)P.pauseVideo();show();};
pill.onclick=()=>{S.off=false;save();show();play();};
setInterval(()=>{if(rdy&&!S.off){const d=P.getDuration();if(d)q(".p i").style.width=100*P.getCurrentTime()/d+"%";}},500);
window.nqMusic=()=>{if(!S.off)play();};show();if(!document.documentElement.classList.contains("gate"))nqMusic();else if(!S.off)make(); // na logowaniu laduje sie po cichu, gra po "Wejdz"
})();
