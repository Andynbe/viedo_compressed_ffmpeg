"use strict";
const $ = id => document.getElementById(id);
const brandImage = document.querySelector(".fanuc-logo-zone img");
brandImage.onerror = () => { brandImage.parentElement.hidden = true; };
if (brandImage.complete && !brandImage.naturalWidth) brandImage.onerror();

const icons = {
  film: "M2 4h20v16H2zM6 4v16M18 4v16M2 9h4m12 0h4M2 15h4m12 0h4M10 9l4 3-4 3z",
  files: "M3 8v13h15M7 3h14v14H7zM13 8l3 2-3 2z",
  queue: "M3 4h3v3H3zM3 11h3v3H3zM3 18h3v3H3zM11 5.5h10m-10 7h10m-10 7h10",
  bolt: "M13 2 3 14h8l-1 8L21 9h-9l2-7z",
  screen: "M2 4h20v13H2zM8 21h8m-4-4v4M6 13l4-4 3 3 3-3 2 2",
  box: "M12 2 21 7v10l-9 5-9-5V7zM3 7l9 5 9-5M12 12v10M8 5l8 4.5",
  gem: "M2 9l5-6h10l5 6-10 12ZM2 9h20M7 3l5 18 5-18",
  sun: "M16.5 12a4.5 4.5 0 1 1-9 0 4.5 4.5 0 0 1 9 0ZM12 2v2m0 16v2M2 12h2m16 0h2M5 5l1 1m12 12 1 1M5 19l1-1M18 6l1-1",
  moon: "M21 14A10 10 0 0 1 10 3a9 9 0 1 0 11 11Z",
  chip: "M5 5h14v14H5zM9 9h6v6H9zM9 2v3m6-3v3M9 19v3m6-3v3M2 9h3m-3 6h3m14-6h3m-3 6h3",
  tray: "M12 3v12m-5-5 5 5 5-5M3 14v6h18v-6",
  video: "M3 4h58v40H3zM13 4v40M51 4v40M3 14h10m38 0h10M3 24h10m38 0h10M3 34h10m38 0h10",
  play: "M5 3v18l16-9z",
  plus: "M12 4v16M4 12h16",
  folder: "M2 5h8l3 3h9v12H2zM2 11h20",
  export: "M4 11v10h16V11M12 15V3M7 8l5-5 5 5",
  shield: "M12 2 4 5v8l3 5 5 4 5-4 3-5V5zM8 12l3 3 5-6",
  stamp: "M3 4h18v16H3zM3 17l6-6 4 4 3-3 5 5M15 8h2v2h-2z",
  frame: "M3 9V4h5m8 0h5v5m0 6v5h-5M8 20H3v-5M8 9h8v6H8z",
  trash: "M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7m4-7v7",
  close: "M6 6l12 12M6 18 18 6",
  check: "M4 12l5 5L20 6",
  ready: "M3 3h18v18H3zM7 12l3 3 7-7",
  clock: "M12 3a9 9 0 1 0 0 18 9 9 0 1 0 0-18ZM12 7v6h4",
  alert: "M12 3 2 21h20zM12 10v4m0 3v.25",
  info: "M12 2a10 10 0 1 0 0 20 10 10 0 1 0 0-20ZM12 11v6m0-10v.5",
  stop: "M4 4h16v16H4zM9 9l6 6m-6 0 6-6",
  back: "M10 5l-7 7 7 7M3 12h18"
};
function icon(name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", name === "video" ? "0 0 64 48" : "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  const solid = name === "play" || name === "bolt";
  const p = document.createElementNS(svg.namespaceURI, "path");
  for (const [k,v] of Object.entries({d: icons[name], fill:solid?"currentColor":"none",
    stroke:solid?"none":"currentColor","stroke-width":2,"stroke-linejoin":"miter","stroke-linecap":"square"})) p.setAttribute(k,v);
  svg.append(p);
  if (name === "video") {
    const play = p.cloneNode();
    play.setAttribute("d","M27 14v20l15-10z");
    play.setAttribute("fill","var(--fanuc-yellow)");
    svg.append(play);
  }
  return svg;
}
document.querySelectorAll("[data-i]").forEach(e => e.replaceWith(icon(e.dataset.i)));
for (const preset of $("profiles").children) preset.append(icon("check"));
function el(tag, cls, text) {
  const node = document.createElement(tag);
  node.className = cls;
  if (text !== undefined) node.textContent = text;
  return node;
}
const state = {videos:[], focus:null, tasks:[], preset:"fast", caps:null, token:"", directory:"",
               defaultDir:"", pending:0, busy:false, pathsReady:false, view:"workspace", revision:-1};
const names = {nvenc:"NVIDIA NVENC", qsv:"Intel QSV", amf:"AMD AMF", cpu:"CPU"};
const running = t => ["queued","running","cancelling"].includes(t.state);
const fileName = path => path.split(/[\\/]/).pop();
const segment = id => $(id).querySelector(".selected").dataset.value;
function selectSegment(id, value) {
  for (const btn of $(id).children) {
    const selected = btn.dataset.value === value;
    btn.classList.toggle("selected", selected);
    btn.setAttribute("aria-pressed", String(selected));
  }
}
function formatSize(n) {
  const unit = Math.min(3, Math.floor(Math.log(Math.max(n,1))/Math.log(1024)));
  return (n / 1024 ** unit).toFixed(unit ? 2 : 0) + " " + ["B","KB","MB","GB"][unit];
}
function duration(n) {
  if (n == null) return "估算中";
  const sec = Math.round(n);
  return [Math.floor(sec / 3600), Math.floor(sec / 60) % 60, sec % 60].map(v=>String(v).padStart(2,"0")).join(":");
}
let toastTimer;
function toast(message, error=false) {
  $("toast").classList.toggle("error",error);
  $("toast").replaceChildren(icon(error?"alert":"info"),el("span","",message));
  $("toast").hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(()=> $("toast").hidden = true, 5000);
}
async function api(route, body) {
  const options = body===undefined ? {} : {method:"POST", headers:{"Content-Type":"application/json","X-App-Token":state.token},body:JSON.stringify(body)};
  const response = await fetch("/api/"+route, options);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error);
  return data;
}
function handle(fn) {
  return async event => {
    try { await fn(event); }
    catch (err) { toast(err.message, true); }
  };
}
function appearance(value) {
  document.documentElement.dataset.theme = value;
  selectSegment("theme",value);
  try { localStorage.setItem("appearance",value); } catch {}
}
let theme = "light";
try { theme = localStorage.getItem("appearance") || theme; } catch {}
appearance(theme);
function view(which) {
  state.view = which;
  for (const b of document.querySelectorAll(".nav")) {
    const active = b.dataset.view===which;
    b.classList.toggle("active", active);
    if (active) b.setAttribute("aria-current","page");
    else b.removeAttribute("aria-current");
  }
  $("workspace").hidden = which !== "workspace";
  $("history").hidden = which !== "history";
  $("title").textContent = which==="workspace"?"视频压缩":"任务队列";
  $("title").classList.toggle("visually-hidden",which==="workspace");
  $("scroll").scrollTop = 0;
  summary();
}
document.querySelectorAll(".nav").forEach(b=> b.onclick=()=>view(b.dataset.view));
function engines() {
  const hevc = state.preset==="compact";
  $("format").textContent = hevc ? "MP4 · HEVC" : "MP4 · H.264";
  if (!state.caps) return;
  const current = $("engine").value;
  const available = Object.keys(names).filter(k=>state.caps.engines[k]?.includes(hevc?"hevc":"h264"));
  $("engine").replaceChildren(new Option("自动最优","auto"), ...available.map(k=>new Option(names[k],k)));
  $("engine").value = available.includes(current) ? current : "auto";
  const key = $("engine").value==="auto" ? available[0] : $("engine").value;
  const engine = $("hardware").parentElement;
  engine.classList.toggle("ready",!!key);
  engine.classList.toggle("error",!key);
  engine.querySelector("svg").replaceWith(icon(key?"ready":"alert"));
  $("hardware").textContent = key ? names[key]+" 已就绪" : "无可用引擎";
  $("hardware").parentElement.title = "已实测通过 " + available.map(k=>names[k]).join("、") + "\n" + state.caps.filters.join(" / ");
  summary();
}
$("engine").onchange = engines;
for (const btn of $("profiles").children) btn.onclick=()=>{
  state.preset = btn.dataset.preset;
  for (const b of $("profiles").children) {
    b.classList.toggle("chosen",b===btn);
    b.setAttribute("aria-pressed",String(b===btn));
  }
  engines();
  if (state.view!=="workspace") view("workspace");
};
function summary() {
  const tasks = state.tasks.filter(running);
  const n = state.videos.length;
  const seeTasks = tasks.length && state.view==="workspace";
  const back = state.view==="history";
  $("start").disabled = !seeTasks && !back && (!n || !state.pathsReady || !!state.pending || !state.caps ||
      $("engine").options.length<2 || state.busy || ($("enabled").checked && !$("image").value));
  $("start").querySelector("span").textContent = seeTasks?"查看进度":back?"返回工作区":"开始压缩";
  const actionIcon = seeTasks?"queue":back?"back":"play";
  if ($("start").dataset.icon !== actionIcon) {
    $("start").querySelector("svg").replaceWith(icon(actionIcon));
    $("start").dataset.icon = actionIcon;
  }
  $("count").textContent = tasks.length || state.tasks.length;
  $("total").textContent = n;
  const mainText = $("summary").querySelector("strong"), sub = $("summary").querySelector("small");
  if (tasks.length || back) {
    mainText.textContent = tasks.length ? tasks.length+" 个任务进行中" : "共 "+state.tasks.length+" 个任务";
    sub.textContent = state.tasks.filter(t=>t.state==="completed").length+" 已完成 · "+state.tasks.filter(t=>t.state==="failed").length+" 失败";
  } else {
    mainText.textContent = state.pending?"正在读取视频信息…":n?n+" 个视频  ·  "+formatSize(state.videos.reduce((a,v)=>a+v.size,0)):"未添加视频";
    sub.textContent = n ? "总时长 "+duration(state.videos.reduce((a,v)=>a+v.duration,0)) : "选择文件后即可开始";
  }
}
function options() {
  return {paths:state.videos.map(v=>v.path), mode:segment("mode"), directory:state.directory,
    suffix:$("suffix").value, overwrite:$("overwrite").checked, limit:+$("limit").value,
    preset:state.preset, engine:$("engine").value, workers:+segment("workers"),
    mark:$("enabled").checked ? {path:$("image").value, mode:segment("sizeMode"), width:+$("width").value,
      position:segment("position"), opacity:+$("opacity").value/100, margin:+$("margin").value} : null};
}
let lastPreview=0;
function safetyHint(message, warning=false) {
  $("safetyText").textContent=message;
  $("safety").classList.toggle("error",warning);
  $("safety").querySelector("svg").replaceWith(icon(warning?"alert":"shield"));
}
async function previewPaths() {
  const ticket=++lastPreview;
  state.pathsReady=false;
  summary();
  const opts=options();
  const custom=opts.mode==="custom";
  $("destination").hidden=!custom;
  $("directory").textContent=$("directory").title=state.directory;
  safetyHint(custom && opts.overwrite?"保留源视频及项目素材，仅覆盖其他同名输出。":"生成新文件，重名时自动编号，保留原视频。",custom && opts.overwrite);
  if (!opts.paths.length) return;
  try {
    const result=await api("preview",opts);
    if (ticket!==lastPreview) return;
    document.querySelectorAll(".video .out").forEach((e,i)=>e.textContent=e.title="输出 → "+result.outputs[i]);
    state.pathsReady=true;
    if (result.replacing) safetyHint("将覆盖 "+result.replacing+" 个同名文件，请核对路径。",true);
  } catch (err) {
    if (ticket===lastPreview) {
      safetyHint(err.message,true);
      document.querySelectorAll(".video .out").forEach(e=>e.textContent="输出路径无效");
    }
  }
  summary();
}
function focusVideo(v) {
  state.focus=v;
  Array.from($("videos").children).forEach((e,i)=>{
    const selected=state.videos[i]===v;
    e.classList.toggle("focus",selected);
    e.setAttribute("aria-current",String(selected));
  });
  const src=v?"/api/frame?path="+encodeURIComponent(v.path):"/scenery.svg";
  if ($("scene").getAttribute("src")!==src) $("scene").src=src;
  $("stageLabel").textContent=v?"视频首帧":"效果预览";
  previewMark();
}
$("scene").onerror=()=>{
  $("scene").src="/scenery.svg";
  $("stageLabel").textContent="首帧不可用 · 示例背景";
};
function videoList() {
  const empty=!state.videos.length;
  $("empty").hidden=!empty;
  $("videos").hidden=empty;
  $("defaults").hidden=false;
  $("clear").hidden=empty;
  $("videos").replaceChildren();
  for (const v of state.videos) {
    const row=el("div","video");
    row.tabIndex=0;
    row.onclick=()=>focusVideo(v);
    row.onkeydown=e=>{
      if(e.target===row && (e.key==="Enter" || e.key===" ")) {
        e.preventDefault();
        focusVideo(v);
      }
    };
    const remove=el("button","link danger");
    remove.title="移除 "+v.name;
    remove.setAttribute("aria-label", remove.title);
    remove.append(icon("close"));
    remove.onclick=e=>{
      e.stopPropagation();
      state.videos=state.videos.filter(x=>x!==v);
      videoList();
    };
    const source=el("span","path",v.folder);
    source.title=v.folder;
    const meta=el("div","meta");
    for(const t of [v.width+" × "+v.height, (v.fps||"—")+" fps",duration(v.duration),formatSize(v.size),
      v.video.toUpperCase()+" / "+(v.audio||"无音频").toUpperCase()]) meta.append(el("span","",t));
    const name=el("strong","",v.name);
    name.title=v.name;
    name.prepend(icon("check"));
    row.append(name,remove,source,meta,el("span","path out","正在计算输出路径…"));
    $("videos").append(row);
  }
  focusVideo(state.videos.includes(state.focus)?state.focus:state.videos[0]);
  previewPaths();
}
async function importFiles(kind) {
  const {paths}=await api(kind==="default"?"default":"dialog",{kind});
  if (!paths.length) {
    if (kind==="default" || kind==="folder") toast("未选择文件夹或目录内没有支持的视频");
    return;
  }
  const added=paths.filter(p=>!state.videos.some(v=>v.path===p));
  if (!added.length) return toast("这些视频已在列表中");
  state.pending++;
  summary();
  try {
    const {videos}=await api("probe",{paths:added});
    const errors=videos.filter(v=>v.error);
    for (const v of videos) if (!v.error && !state.videos.some(x=>x.path===v.path)) state.videos.push(v);
    if (errors.length) toast(errors.length+" 个视频读取失败 · "+errors[0].error,true);
    videoList();
  } finally {
    state.pending--;
    summary();
  }
}
$("add").onclick=handle(()=>importFiles("videos"));
$("folder").onclick=handle(()=>importFiles("folder"));
$("defaults").onclick=handle(()=>importFiles("default"));
$("clear").onclick=()=>{state.videos=[];videoList();};
$("chooseDir").onclick=handle(async()=>{
  const {paths}=await api("dialog",{kind:"output"});
  if (paths[0]) { state.directory=paths[0]; previewPaths(); }
});
$("resetDir").onclick=()=>{state.directory=state.defaultDir;previewPaths();};
$("overwrite").onchange=$("suffix").oninput=previewPaths;
function previewMark() {
  const opts=options();
  const mark=opts.mark;
  const frame=$("frame"), wmPreview=$("wmPreview");
  $("controls").disabled=!mark;
  $("markState").textContent=mark?"已开启":"已关闭";
  $("margin").disabled=segment("position")==="center";
  for (const id of ["width","opacity","margin"]) {
    const slider=$(id);
    const pct=100*(+slider.value-slider.min)/(slider.max-slider.min);
    slider.parentElement.style.setProperty("--pct",pct+"%");
    $(id+"Val").value=slider.value+(id==="margin" || (id==="width" && segment("sizeMode")==="pixels")?" px":"%");
    slider.setAttribute("aria-valuetext",$(id+"Val").value);
  }
  let {width:w,height:h}=state.focus||{width:1920,height:1080};
  const k=opts.limit?Math.min(1,opts.limit/h,Math.round(opts.limit*16/9)/w):1;
  const even=n=>Math.max(2,2*Math.floor(n/2));
  w=even(w*k); h=even(h*k);
  const aspect=w/h;
  frame.style.width=Math.min(100,100*aspect*9/16)+"%";
  frame.style.height=Math.min(100,100/aspect*16/9)+"%";
  $("resolution").textContent=w+" × "+h;
  $("stage").title="输出 "+$("resolution").textContent;
  wmPreview.hidden=!mark || !wmPreview.naturalWidth || !mark.path;
  if (wmPreview.hidden) return;
  const center=mark.position==="center";
  const m=center?0:Math.min(mark.margin,Math.floor((Math.min(w,h)-2)/2));
  const iw=wmPreview.naturalWidth, ih=wmPreview.naturalHeight;
  const scale=Math.min((mark.mode==="percent"?w*mark.width/100:mark.width)/iw,(w-2*m)/iw,(h-2*m)/ih);
  const a=even(iw*scale+.5), b=even(ih*scale+.5);
  const x=center?(w-a)/2:mark.position.endsWith("right")?w-a-m:m;
  const y=center?(h-b)/2:mark.position.startsWith("bottom")?h-b-m:m;
  Object.assign(wmPreview.style,{width:100*a/w+"%",height:100*b/h+"%",left:200*Math.floor(x/2)/w+"%",
    top:200*Math.floor(y/2)/h+"%",opacity:mark.opacity});
  $("stage").title="输出 "+w+" × "+h+" · 水印 "+a+" × "+b;
}
function changeImage() {
  const path=$("image").value;
  $("wmPreview").hidden=true;
  if (path) $("wmPreview").src="/api/image?path="+encodeURIComponent(path);
  $("image").title=path;
  summary();
}
function addImage(path) {
  if (![...$("image").options].some(o=>o.value===path)) $("image").add(new Option(fileName(path),path));
}
$("chooseImage").onclick=handle(async()=>{
  const {paths}=await api("dialog",{kind:"image"});
  if (paths[0]) {
    addImage(paths[0]);
    $("image").value=paths[0];
    changeImage();
  }
});
$("wmPreview").onload=previewMark;
$("wmPreview").onerror=()=>toast("水印图片无法预览，请更换图片",true);
$("image").onchange=changeImage;
$("enabled").onchange=()=>{previewMark();summary();};
for(const id of ["width","opacity","margin","limit"]) $(id).oninput=previewMark;
const sizes={percent:50,pixels:1500};
for (const group of document.querySelectorAll(".segments")) {
  selectSegment(group.id, segment(group.id));
  for (const btn of group.children) btn.onclick=()=>{
    const id=group.id, value=btn.dataset.value;
    if (id==="sizeMode") sizes[segment(id)]=+$("width").value;
    selectSegment(id,value);
    if (id==="theme") return appearance(value);
    if (id==="sizeMode") {
      $("width").max=value==="percent"?100:4096;
      $("width").value=sizes[value];
    }
    if (id==="mode") previewPaths();
    previewMark();
  };
}
$("help").onclick=()=>toast("默认同时压缩 2 个视频。显存不足时选 1，资源充足时可选 3。");
const statusText={queued:"等待中",running:"压缩中",cancelling:"正在取消",completed:"已完成",failed:"失败",cancelled:"已取消"};
const statusIcons={queued:"clock",running:"play",cancelling:"clock",completed:"ready",failed:"alert",cancelled:"stop"};
const pipeNames={cuda:"全 GPU","gpu-overlay":"CUDA 解码 + GPU 叠加",hybrid:"CUDA 解码 + CPU 滤镜",software:"软件解码"};
function renderTasks(data) {
  if (data.revision<=state.revision) return;
  const wasBusy=state.tasks.some(running);
  state.revision=data.revision;
  state.tasks=data.tasks;
  const history=$("history");
  if (!state.tasks.length) {
    const blank=el("section","blank","还没有压缩任务");
    blank.prepend(icon("queue"));
    history.replaceChildren(blank);
  }
  for (const t of state.tasks) {
    let row=$("task-"+t.id);
    if (!row) {
      history.querySelector(".blank")?.remove();
      row=el("section","task");
      row.id="task-"+t.id;
      history.prepend(row);
    }
    row.className="task "+t.state;
    const top=el("div","task-head");
    const status=el("span","",statusText[t.state]+" · "+t.progress.toFixed(1)+"%");
    status.prepend(icon(statusIcons[t.state]));
    const name=el("strong","",t.name);
    name.title=t.name;
    top.append(name,status);
    const meta=el("div","meta");
    if (t.encoder) meta.append(el("span","",[t.encoder,pipeNames[t.pipeline],
      t.audio_mode==="copy"?"AAC 直通":t.audio_mode==="none"?"无音频":"音频重编码"].join("  ·  ")));
    const bar=el("progress","");
    bar.setAttribute("aria-label",t.name+" 压缩进度");
    bar.max=100;bar.value=t.progress;
    const bottom=el("div","task-bottom");
    const estimate = t.state==="running" && t.progress>=5 && t.output_size>=262144 && t.size>0;
    const pct = t.saved ?? (estimate ? 100*(1-t.output_size*100/t.progress/t.size) : null);
    const saved=pct==null?"":" · "+(t.saved==null?"预计":"")+(pct>=0?"节省 ":"增大 ")+Math.abs(pct).toFixed(1)+"%";
    bottom.append(el("span","",formatSize(t.size)+" → "+(t.output_size?formatSize(t.output_size):"—")+saved));
    if (t.state==="running") bottom.append(el("span","",(t.speed?t.speed.toFixed(1)+"x":"测速中")+" · 剩余 "+duration(t.eta)));
    if (t.state==="completed") bottom.append(el("span","",t.elapsed+" 秒"));
    if (running(t) || t.state==="completed") {
      const done=t.state==="completed";
      const action=el("button",done?"link":"link danger",done?"打开所在目录":"取消");
      action.prepend(icon(done?"folder":"stop"));
      action.disabled=t.state==="cancelling";
      action.onclick=handle(()=>api(done?"reveal":"cancel",{id:t.id}));
      bottom.append(action);
    }
    row.replaceChildren(top,el("span","path",t.output),meta,bar,bottom);
    if(t.error) row.append(el("div","error details",t.error));
    if(t.retries.length) {
      const details=el("details","details");
      details.append(el("summary","","已切换兼容管线 · "+t.retries.length+" 次"),el("div","",t.retries.join("\n")));
      row.append(details);
    }
  }
  if (wasBusy && !state.tasks.some(running)) previewPaths();
  summary();
}
$("start").onclick=handle(async()=>{
  if (state.view==="history") return view("workspace");
  if (state.tasks.some(running)) return view("history");
  state.busy=true;
  summary();
  try {
    const opts=options();
    if (opts.mode==="custom" && opts.overwrite) {
      const {replacing}=await api("preview",opts);
      if (replacing && !confirm("将覆盖 "+replacing+" 个已有输出文件。是否继续？")) return;
    }
    await api("tasks",opts);
    renderTasks(await api("tasks"));
    view("history");
  } finally {state.busy=false;summary();}
});
async function boot() {
  const health=await api("health");
  state.token=health.token;
  state.directory=state.defaultDir=health.directory;
  const heartbeat=()=>api("heartbeat",{}).catch(()=>toast("本地服务连接中断，请重新启动应用",true));
  heartbeat();
  setInterval(heartbeat,15000);
  const events=new EventSource("/api/events");
  events.onmessage=e=>renderTasks(JSON.parse(e.data));
  events.onerror=()=>api("tasks").then(renderTasks).catch(()=>{});
  const marks=(await api("watermarks")).paths;
  marks.forEach(addImage);
  if (marks.length) $("image").value=marks.find(p=>fileName(p)==="FANUCLOGO.png")||marks[0];
  else $("enabled").checked=false;
  changeImage();
  videoList();
  while(!state.caps) {
    const caps=await api("capabilities");
    if (caps.ready) state.caps=caps;
    else await new Promise(resolve=>setTimeout(resolve,500));
  }
  engines();
  if (!$("engine").options[1]) toast("未检测到可用编码器，请检查 FFmpeg 和系统 PATH。",true);
}
handle(boot)();
