"""终版 page for the 「审片」 app: the full master that `src.editor.render --final` writes, with the same chat box as the
other pages (creator 2026-12-06: 「完整的 MP4 好了以后，也要能在审片页里面能看。可以做成一个单独的 tab」).

Notes carry `ctx = {final, final_t, page: "final"}` so agents can tell a note on the master from one on a preview.

Mounted on footage_player (`register(app, get_project)`), so it shares that server's chat thread:
    GET /final                   the page
    GET /api/final               {files: [{name, size, mtime, dur, ext}] newest first, render: {...} | null}
    GET /final/video/<name>      the file itself, streamed with Range support (7–14 GB: never read into memory,
                                 never transcoded; send_file(conditional=True) serves 206 partial responses)
The master is `02 - Export/<project>.mov` (render.py); any other .mov / .mp4 directly in 02 - Export counts too
(a renamed or older master), newest first. Half-written `*.part.mp4` files are skipped. Read-only.
"""
import json
import os
import subprocess

from flask import Response, abort, jsonify, send_file

from . import edl as E
from . import chat as CHAT
from . import theme as THEME
from . import appbridge as AB
from . import miniplayer as MP

EXT = (".mov", ".mp4", ".m4v")
_DUR = {}   # (path, size, mtime) -> seconds


def export_dir(project):
    return os.path.join(E.project_dir(project), "02 - Export")


def _dur(path, st):
    key = (path, st.st_size, st.st_mtime)
    if key not in _DUR:
        try:
            out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                                 capture_output=True, text=True, timeout=20).stdout.strip()
            _DUR[key] = round(float(out), 2)
        except (ValueError, subprocess.SubprocessError, OSError):
            _DUR[key] = 0.0
    return _DUR[key]


def list_finals(project):
    """Masters in 02 - Export (top level only), newest first."""
    d = export_dir(project)
    try:
        names = [f for f in os.listdir(d) if f.lower().endswith(EXT) and not f.startswith(".") and ".part." not in f]
    except OSError:
        return []
    out = []
    for n in names:
        p = os.path.join(d, n)
        try:
            st = os.stat(p)
        except OSError:
            continue
        if not os.path.isfile(p) or st.st_size < 1024:
            continue
        out.append({"name": n, "size": st.st_size, "mtime": st.st_mtime, "dur": _dur(p, st),
                    "ext": os.path.splitext(n)[1].lower()})
    return sorted(out, key=lambda f: -f["mtime"])


def render_state(project):
    """The running --final render, if any (render_status.json), so the tab can say it is on its way."""
    try:
        with open(os.path.join(E.edit_dir(project), "render_status.json"), encoding="utf-8") as f:
            st = json.load(f)
    except (OSError, ValueError):
        return None
    if st.get("mode") != "final" or st.get("state") != "running":
        return None
    return {"step": st.get("step") or "", "progress": st.get("progress") or 0}


def register(app, get_project):
    @app.get("/final")
    def final_index():
        return Response(PAGE.replace("__TITLE__", os.path.basename(os.path.normpath(get_project()))), mimetype="text/html")

    @app.get("/api/final")
    def api_final():
        proj = get_project()
        return jsonify({"files": list_finals(proj), "render": render_state(proj)})

    @app.get("/final/video/<path:name>")
    def final_video(name):
        if name not in {f["name"] for f in list_finals(get_project())}:
            abort(404)
        # WebKit plays HEVC in a .mov served as video/mp4 as well; one type keeps <video> from second-guessing it
        resp = send_file(os.path.join(export_dir(get_project()), name), mimetype="video/mp4", conditional=True,
                         max_age=0)
        resp.headers["Accept-Ranges"] = "bytes"
        return resp


PAGE = r"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__ · 终版</title>
<style>
__THEME_CSS__
html,body{height:100%}
.app{display:flex;flex-direction:column;height:100vh}
.body{flex:1;min-height:0;display:grid;grid-template-columns:minmax(0,1fr) clamp(340px,28vw,460px)}
main{min-height:0;overflow:auto;padding:var(--sp-4);display:flex;flex-direction:column;gap:var(--sp-3)}
.vw{position:relative;background:var(--stage);border-radius:var(--r-lg);overflow:hidden;box-shadow:var(--sh-1);
  width:100%;aspect-ratio:16/9;max-height:calc(100vh - 170px)}
.vw.tall{aspect-ratio:9/16;width:auto;height:calc(100vh - 170px);align-self:center}
.vw video{width:100%;height:100%;object-fit:contain;display:block;background:#000}
.info{display:flex;flex-wrap:wrap;align-items:center;gap:6px 14px;font-size:13px;color:var(--text-3)}
.info b{color:var(--text);font-weight:600}
.info .fn{font-family:var(--mono);font-size:12px;color:var(--text)}
.info select{height:28px;border:1px solid var(--line-2);border-radius:var(--r-sm);background:var(--surface);padding:0 8px;font-size:12px}
.rates{display:inline-flex;gap:4px}
.rates button{height:26px;padding:0 8px;font-size:12px}
.rates button.on{color:var(--accent);border-color:var(--accent-line);background:var(--accent-soft)}
.empty{color:var(--text-3);padding:60px 20px;text-align:center;line-height:1.9}
.empty b{display:block;color:var(--text);font-size:17px;font-weight:600;margin-bottom:4px}
.bar{height:6px;border-radius:3px;background:var(--surface-3);overflow:hidden;width:260px;margin:12px auto 0}
.bar i{display:block;height:100%;background:var(--accent)}
.rail{display:flex;flex-direction:column;padding:var(--sp-4) var(--sp-4) var(--sp-4) 0;min-height:0}
#chatDock{flex:1;min-height:0;overflow:hidden}
#chatDock #cb{border:0;border-radius:0}
</style></head><body>
<div class="app">
<header class="hdr"><span class="kind">终版</span><span class="sep"></span><span class="pname">__TITLE__</span>
  <span class="meta" id="hmeta"></span><span class="sp"></span>
  <span class="meta"><kbd>空格</kbd> 播放 · <kbd>←</kbd><kbd>→</kbd> 5 秒 · <kbd>J</kbd><kbd>K</kbd><kbd>L</kbd> · <kbd>,</kbd><kbd>.</kbd> 逐帧 · <kbd>C</kbd> 写评论</span></header>
<div class="body">
<main id="main"><div class="empty">加载中…</div></main>
<aside class="rail"><div id="chatDock" class="panel"></div></aside>
</div></div>
<script>
const $=id=>document.getElementById(id);
const esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const fmt=t=>{t=Math.max(0,t||0);const h=Math.floor(t/3600),m=Math.floor(t%3600/60),s=Math.floor(t%60);
  return (h?h+':'+String(m).padStart(2,'0'):m)+':'+String(s).padStart(2,'0')};
const gb=b=>b>=1e9?(b/1e9).toFixed(1)+' GB':(b/1e6).toFixed(0)+' MB';
const when=s=>{const d=new Date(s*1000),p=n=>String(n).padStart(2,'0');return `${d.getMonth()+1}月${d.getDate()}日 ${p(d.getHours())}:${p(d.getMinutes())}`};
let files=[],sel=null,sig='',RATE=1;
const vid=()=>document.querySelector('#main video');
function info(f){return `<span class="fn" title="02 - Export/${esc(f.name)}">${esc(f.name)}</span>`
  +`<span>时长 <b>${fmt(f.dur)}</b></span><span>大小 <b>${gb(f.size)}</b></span><span>渲染于 <b>${when(f.mtime)}</b></span>`
  +(files.length>1?`<select id="pick" title="02 - Export 里的其他版本">${files.map(x=>`<option value="${esc(x.name)}"${x.name===f.name?' selected':''}>${esc(x.name)} · ${when(x.mtime)}</option>`).join('')}</select>`:'')
  +'<span class="sp" style="flex:1"></span><span class="rates">'+[1,1.25,1.5,2].map(r=>`<button type="button" data-r="${r}"${r===RATE?' class="on"':''}>${r}×</button>`).join('')+'</span>'}
function show(f,t){sel=f.name;
  $('main').innerHTML=`<div class="vw"><video playsinline preload="auto" src="/final/video/${encodeURIComponent(f.name)}"></video></div><div class="info">${info(f)}</div>`;
  $('hmeta').innerHTML=`<b>${fmt(f.dur)}</b> · ${gb(f.size)}`;
  const v=vid();v.playbackRate=RATE;mp(v);   // our controls: the browser's own dim the picture on hover (creator 12/07)
  v.addEventListener('loadedmetadata',()=>{if(v.videoHeight>v.videoWidth)v.parentElement.classList.add('tall');v.currentTime=t||0.01},{once:true});   // WebKit paints no frame until a seek
  v.addEventListener('error',()=>{const e=document.createElement('div');e.className='empty';
    e.innerHTML='<b>这个文件在这里播不了</b>可以在访达里用 QuickTime 打开：02 - Export/'+esc(f.name);v.parentElement.replaceWith(e)});
  const p=$('pick');if(p)p.onchange=()=>{const g=files.find(x=>x.name===p.value);if(g)show(g)};
  document.querySelectorAll('.rates button').forEach(b=>{b.addEventListener('mousedown',e=>e.preventDefault());b.onclick=()=>setRate(+b.dataset.r)})}
function setRate(r){RATE=r;const v=vid();if(v)v.playbackRate=r;document.querySelectorAll('.rates button').forEach(b=>b.classList.toggle('on',+b.dataset.r===r))}
async function load(){let j;try{j=await (await fetch('/api/final')).json()}catch(e){return}
  const s=JSON.stringify([j.files.map(f=>[f.name,f.mtime,f.size]),j.render&&!j.files.length?Math.round(j.render.progress*100):null]);
  if(s===sig)return;sig=s;files=j.files;
  if(!files.length){sel=null;$('hmeta').textContent='';
    $('main').innerHTML='<div class="empty"><b>还没有最终成片</b>'+(j.render?`终版正在渲染：${esc(j.render.step)}<div class="bar"><i style="width:${Math.round(j.render.progress*100)}%"></i></div>`
      :'渲染好以后（02 - Export 里的 .mov / .mp4）会自动出现在这里')+'</div>';return}
  const keep=files.find(f=>f.name===sel), v=vid();
  if(keep&&v){$('main').querySelector('.info').innerHTML=info(keep);   // same file: keep the playhead, refresh the facts
    const p=$('pick');if(p)p.onchange=()=>{const g=files.find(x=>x.name===p.value);if(g)show(g)};
    document.querySelectorAll('.rates button').forEach(b=>{b.addEventListener('mousedown',e=>e.preventDefault());b.onclick=()=>setRate(+b.dataset.r)});return}
  show(files[0])}
load();setInterval(load,15000);
document.addEventListener('keydown',e=>{const v=vid();
  if(e.metaKey||e.ctrlKey||e.altKey||!v||/INPUT|SELECT|TEXTAREA/.test(e.target.tagName))return;
  if(e.key===' ')v.paused?v.play().catch(()=>{}):v.pause();
  else if(e.key==='ArrowLeft')v.currentTime=Math.max(0,v.currentTime-5);
  else if(e.key==='ArrowRight')v.currentTime=Math.min(v.duration||1e9,v.currentTime+5);
  else return;
  e.preventDefault();e.stopPropagation()},true);
document.addEventListener('mouseup',()=>{const a=document.activeElement;if(a&&(a.tagName==='BUTTON'||a.tagName==='VIDEO'))a.blur()});
window.chatCtx=()=>{const v=vid();return v&&sel?{final:sel,final_t:Math.round((v.currentTime||0)*10)/10}:{}};
window.chatVideo=()=>vid();
window.chatSeek=async m=>{const c=m.ctx||{};if(c.final_t==null)return null;
  const f=files.find(x=>x.name===c.final)||files[0];if(!f)return null;
  if(f.name!==sel)show(f,Math.max(0,c.final_t-1));else{const v=vid();v.currentTime=Math.max(0,c.final_t-1)}
  const v=vid();if(v)v.play().catch(()=>{});return {label:'终版 '+fmt(c.final_t)}};
window.appHooks={kind:'final',video:()=>vid(),rate:()=>RATE,setRate:r=>setRate(r),
  here:()=>{const v=vid();return v?{final_t:Math.round((v.currentTime||0)*10)/10}:{}},
  seek:d=>{const v=vid();if(v&&d.t!=null)v.currentTime=Math.max(0,+d.t)}};
</script></body></html>
"""
PAGE = MP.inject(AB.inject(CHAT.inject(PAGE.replace("__THEME_CSS__", THEME.CSS), "final")))
