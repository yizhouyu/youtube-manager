"""Small on-picture controls for the Shorts and 终版 pages: play, progress (click / drag), time, mute, fullscreen.

They replace the browser's own controls, which lay a dark scrim over the picture on hover (creator 12/07: 「鼠标悬停在
播放器上，播放器会变暗一点」 — the picture must keep its brightness). Nothing here darkens the frame: the bar is
white marks with drop shadows, no gradient, no backdrop. Shown while paused or when the pointer moves; fades after
2 s of stillness while playing.

    page = MP.inject(page)          # CSS + JS once per page
    mp(videoEl)                     # in the page, after the <video> (without `controls`) sits in a position:relative box
"""

CSS = r"""<style>
.mp{position:absolute;inset:0;z-index:5;pointer-events:none;color:#fff;transition:opacity .2s}
.mp.idle .mpbar{opacity:0}
.mp.idle .mpbar *{pointer-events:none}
.mpbig{position:absolute;left:50%;top:50%;width:64px;height:64px;margin:-32px 0 0 -32px;border-radius:50%;
  background:rgba(0,0,0,.42);display:grid;place-items:center;pointer-events:none;transition:opacity .15s}
.mp.playing .mpbig{opacity:0}
.mpbar{position:absolute;left:0;right:0;bottom:0;padding:0 10px 4px;pointer-events:none;transition:opacity .25s}
.mpbar>*{pointer-events:auto}
.mptr{position:relative;height:16px;cursor:pointer;touch-action:none}
.mptr i{position:absolute;left:0;right:0;bottom:6px;height:4px;border-radius:2px;background:rgba(255,255,255,.35);
  box-shadow:0 0 0 .5px rgba(0,0,0,.35),0 1px 3px rgba(0,0,0,.35);overflow:hidden;transition:height .1s,bottom .1s}
.mptr:hover i{height:6px;bottom:5px}
.mptr b{position:absolute;left:0;top:0;bottom:0;width:0;background:#fff}
.mptr u{position:absolute;bottom:4px;width:12px;height:12px;margin-left:-6px;border-radius:50%;background:#fff;
  box-shadow:0 1px 3px rgba(0,0,0,.5);transform:scale(0);transition:transform .1s}
.mptr:hover u,.mptr.drag u{transform:scale(1)}
.mprow{display:flex;align-items:center;gap:2px;height:34px}
.mprow button{width:32px;height:32px;padding:0;border:0;border-radius:7px;background:transparent;color:#fff;display:grid;place-items:center;
  filter:drop-shadow(0 1px 1.5px rgba(0,0,0,.6))}
.mprow button:hover{background:rgba(255,255,255,.14)}
.mprow .t{margin-left:4px;font-size:12px;font-weight:500;font-variant-numeric:tabular-nums;white-space:nowrap;text-shadow:0 0 3px rgba(0,0,0,.85),0 1px 2px rgba(0,0,0,.8)}
.mprow .sp{flex:1}
:fullscreen>.mp .mpbar,:-webkit-full-screen>.mp .mpbar{padding:0 18px 8px}
:fullscreen:has(>.mp){width:100vw !important;height:100vh !important;max-height:none !important;aspect-ratio:auto !important;border-radius:0 !important;background:#000}
:-webkit-full-screen:has(>.mp){width:100vw !important;height:100vh !important;max-height:none !important;aspect-ratio:auto !important;border-radius:0 !important;background:#000}
</style>"""

JS = r"""<script>
window.mp=function(v){const box=v.parentElement;if(!box||box.querySelector(':scope>.mp'))return;
  const I={play:'<svg width="18" height="18" viewBox="0 0 16 16" fill="currentColor"><path d="M4.5 2.8v10.4L13 8z"/></svg>',
    pause:'<svg width="18" height="18" viewBox="0 0 16 16" fill="currentColor"><rect x="3.5" y="2.5" width="3" height="11" rx=".8"/><rect x="9.5" y="2.5" width="3" height="11" rx=".8"/></svg>',
    vol:'<svg width="18" height="18" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"><path d="M2.5 6h2.5l3.5-3v10L5 10H2.5z" fill="currentColor"/><path d="M11 5.5a3.5 3.5 0 0 1 0 5M12.8 3.6a6 6 0 0 1 0 8.8" stroke-linecap="round"/></svg>',
    mute:'<svg width="18" height="18" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"><path d="M2.5 6h2.5l3.5-3v10L5 10H2.5z" fill="currentColor"/><path d="M11 6l4 4M15 6l-4 4" stroke-linecap="round"/></svg>',
    fs:'<svg width="17" height="17" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M2.5 6V2.5H6M10 2.5h3.5V6M13.5 10v3.5H10M6 13.5H2.5V10"/></svg>',
    big:'<svg width="26" height="26" viewBox="0 0 16 16" fill="#fff"><path d="M5 3v10l8.2-5z"/></svg>'};
  const ui=document.createElement('div');ui.className='mp';
  ui.innerHTML='<div class="mpbig">'+I.big+'</div><div class="mpbar"><div class="mptr"><i><b></b></i><u></u></div>'
    +'<div class="mprow"><button type="button" data-a="play" title="播放 / 暂停（空格）"></button><span class="t"></span><span class="sp"></span>'
    +'<button type="button" data-a="mute" title="静音"></button><button type="button" data-a="fs" title="全屏">'+I.fs+'</button></div></div>';
  box.appendChild(ui);
  const tr=ui.querySelector('.mptr'),pl=tr.querySelector('b'),dot=tr.querySelector('u'),tm=ui.querySelector('.t'),
    bp=ui.querySelector('[data-a=play]'),bm=ui.querySelector('[data-a=mute]');
  const fmt=t=>{t=Math.max(0,t||0);const h=Math.floor(t/3600),m=Math.floor(t%3600/60),s=Math.floor(t%60);return (h?h+':'+String(m).padStart(2,'0'):m)+':'+String(s).padStart(2,'0')};
  let drag=false,idleT=0;
  function draw(){const d=v.duration||0,p=d?Math.min(1,v.currentTime/d):0;pl.style.width=p*100+'%';dot.style.left=p*100+'%';
    tm.textContent=fmt(v.currentTime)+' / '+fmt(d);bp.innerHTML=v.paused?I.play:I.pause;bm.innerHTML=v.muted||!v.volume?I.mute:I.vol;
    ui.classList.toggle('playing',!v.paused)}
  function poke(){ui.classList.remove('idle');clearTimeout(idleT);idleT=setTimeout(()=>{if(!v.paused&&!drag)ui.classList.add('idle')},2000)}
  ['timeupdate','durationchange','loadedmetadata','play','pause','volumechange','seeked'].forEach(e=>v.addEventListener(e,draw));
  v.addEventListener('loadedmetadata',()=>{if(!v.currentTime)v.currentTime=0.001},{once:true});   // WebKit paints no frame until a seek
  v.addEventListener('play',poke);v.addEventListener('pause',()=>{clearTimeout(idleT);ui.classList.remove('idle')});
  box.addEventListener('mousemove',poke);box.addEventListener('mouseleave',()=>{if(!v.paused)ui.classList.add('idle')});
  const seekAt=e=>{const r=tr.getBoundingClientRect();if(v.duration)v.currentTime=Math.max(0,Math.min(1,(e.clientX-r.left)/r.width))*v.duration;draw()};
  tr.addEventListener('pointerdown',e=>{e.preventDefault();e.stopPropagation();drag=true;tr.classList.add('drag');tr.setPointerCapture(e.pointerId);seekAt(e)});
  tr.addEventListener('pointermove',e=>{if(drag)seekAt(e)});
  tr.addEventListener('pointerup',()=>{drag=false;tr.classList.remove('drag');poke()});
  ui.querySelectorAll('button').forEach(b=>{b.addEventListener('mousedown',e=>e.preventDefault());b.addEventListener('pointerdown',e=>e.stopPropagation())});
  bp.onclick=e=>{e.stopPropagation();v.paused?v.play().catch(()=>{}):v.pause()};
  bm.onclick=e=>{e.stopPropagation();v.muted=!v.muted};
  const fsEl=()=>document.fullscreenElement||document.webkitFullscreenElement;
  function fs(){if(fsEl()){(document.exitFullscreen||document.webkitExitFullscreen).call(document);return}
    const f=box.requestFullscreen||box.webkitRequestFullscreen;if(f){try{const p=f.call(box);if(p&&p.catch)p.catch(()=>v.webkitEnterFullscreen&&v.webkitEnterFullscreen())}catch(e){}}
    else if(v.webkitEnterFullscreen)v.webkitEnterFullscreen()}
  ui.querySelector('[data-a=fs]').onclick=e=>{e.stopPropagation();fs()};
  v.addEventListener('click',()=>{v.paused?v.play().catch(()=>{}):v.pause()});
  v.addEventListener('dblclick',e=>{e.preventDefault();fs()});
  draw()};
</script>"""


def inject(page):
    return page.replace("</head>", CSS + "</head>", 1).replace("</body>", JS + "</body>", 1)
