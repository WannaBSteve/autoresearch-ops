"use strict";

const $ = (id) => document.getElementById(id);
let current = {runs: [], agents: [], resources: [], sources: [], studies: []};
let selectedTrace = "";
let trace = null;
let selectedStage = 0;
let selectedTab = ["results", "data", "flow", "rollouts"].includes(new URLSearchParams(location.search).get("tab")) ? new URLSearchParams(location.search).get("tab") : "results";
const familyNames = {
  look_at_obj_in_light: "寻找并照亮物体", pick_and_place_simple: "取放物体",
  pick_clean_then_place_in_recep: "清洗后放置", pick_cool_then_place_in_recep: "冷却后放置",
  pick_heat_then_place_in_recep: "加热后放置", pick_two_obj_and_place: "双物体放置"
};
const originNames = {public_context_teacher:"教师候选",factual_policy:"原始策略",current_policy_sample:"当前策略采样",public_menu_exploration:"环境菜单探索"};
const classNames = {public_dominance:"公开证据更优",public_exact:"精确见证"};
const stages = [
  {title:"当前策略出发", short:"跑原始任务，找真实失败", input:"当前学生策略 + ALFWorld 任务", output:"原始 rollout 与失败轨迹", key:"source_rollouts"},
  {title:"定位卡点", short:"沿公开子目标找阻塞决策", input:"失败轨迹 + 公开里程碑", output:"待比较的决策状态", key:"groups"},
  {title:"提出替代动作", short:"教师仅看公开上下文", input:"学生原动作 + 环境反馈", output:"可执行候选动作", key:"teacher"},
  {title:"同状态反事实执行", short:"替代后交还同一冻结学生", input:"相同前缀 + 候选动作", output:"候选/原始分支的实际后果", key:"branch_episodes"},
  {title:"筛选训练数据", short:"只有有因果见证才入正例", input:"分支后果 + 公开等价审计", output:"纠正样本 + 成功轨迹回放", key:"rows"},
  {title:"更新并回测", short:"训练后完整 Valid-Seen 选择", input:"训练样本 + 当前策略", output:"新策略、曲线与评测结果", key:"training"}
];
function el(tag, className = "", value = "") {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (value !== undefined && value !== null) node.textContent = String(value);
  return node;
}
function put(id, ...children) { $(id).replaceChildren(...children); }
function fmt(n) { return Number.isFinite(Number(n)) ? Number(n).toLocaleString("zh-CN") : "—"; }
function age(value) {
  const time = Date.parse(value || "");
  if (!Number.isFinite(time)) return "时间未知";
  const diff = Math.max(0, Math.floor((Date.now()-time)/1000));
  return diff < 60 ? `${diff} 秒前` : diff < 3600 ? `${Math.floor(diff/60)} 分钟前` : `${Math.floor(diff/3600)} 小时前`;
}
function row(label, value) { const item=el("div","mini-row"); item.append(el("span","",label),el("strong","",value)); return item; }
function study() { return (current.studies || []).find((s)=>s.id==="nirvana"); }
function run() { return [...(current.runs||[])].filter((r)=>r.project==="nirvana").sort((a,b)=>Date.parse(b.observed_at||0)-Date.parse(a.observed_at||0))[0]; }
function stateText(stage) { return ({testing:"检查测试",collecting_source:"采集轨迹",acquiring:"寻找卡点",building_data:"生成训练数据",training:"训练中",evaluating_seen:"回测中",selecting:"选择策略",failed:"已中断"})[stage] || stage || "未知"; }
function failureText(s,r) {
  const reason=s?.training_error||r?.reason||"";
  return /signal:\s*15/.test(reason)?"训练进程收到 SIGTERM（信号 15）；现有记录未说明终止来源。":reason||"运行中断，原因尚未记录。";
}
function showTab(id) {
  selectedTab=id;
  $("key-numbers").hidden=id!=="results";
  document.querySelector(".hero").classList.toggle("compact",id!=="results");
  document.querySelectorAll(".tab-panel").forEach((panel)=>{panel.hidden=panel.id!==id;});
  document.querySelectorAll(".tab").forEach((button)=>{
    const active=button.dataset.tab===id;
    button.classList.toggle("active",active);
    if(active)button.setAttribute("aria-current","page");else button.removeAttribute("aria-current");
  });
  const url=new URL(location.href);url.searchParams.set("tab",id);history.replaceState(null,"",url);
}

function renderHero(s, r) {
  const source=(current.sources||[]).find((x)=>x.id==="nirvana");
  const fresh=source && source.status==="connected" && Date.now()-Date.parse(source.observed_at||0)<120000;
  $("connection").textContent=fresh?"已同步":"同步中断";
  $("connection").className=`connection ${fresh?"connected":"disconnected"}`;
  $("last-update").textContent=`更新于 ${age(s?.observed_at||r?.observed_at)}`;
  $("run-name").textContent=s?.prefix||r?.id||"无运行记录";
  $("run-title").textContent=s?.prefix?.replace(/^cycle_(\d+)_nirvana_v(\d+)$/i,"Cycle $1 · Nirvana v$2").replaceAll("_"," ")||"当前实验";
  const f=s?.frontiers||{}, d=s?.dataset||{};
  if (!s) $("headline").textContent="尚未读到实验记录。";
  else if (s.stage==="training") {const losses=s.current_losses||[],last=losses.at(-1);$("headline").textContent=last?`${stateText(s.stage)} · 第 ${last.step} 步 loss ${Number(last.loss).toFixed(2)} · 本轮未评测`:`${stateText(s.stage)} · 暂无 loss · 本轮未评测`;}
  else if (s.stage==="failed") $("headline").textContent="已中断 · 本轮未评测";
  else $("headline").textContent=`${stateText(s.stage)} · ${fmt(f.source_rollouts)} 条原始轨迹 · ${fmt(d.correction_pages)} 个纠正点`;
  const alert=$("notice");
  if (s?.stage==="failed") {alert.hidden=false;alert.textContent=failureText(s,r);}
  else if (!fresh) {alert.hidden=false;alert.textContent="数据暂未更新；页面显示的是上次快照。";}
  else alert.hidden=true;
  const cards=[
    ["原始轨迹",fmt(f.source_rollouts),"本轮采集"],
    ["失败轨迹",fmt(f.source_failures),"进入卡点搜索"],
    ["纠正点",fmt(d.correction_pages),"经过分支验证"],
    ["训练行",fmt(d.rows),`${fmt(d.success_replay_rows)} 条成功回放 + ${fmt(d.correction_pages)} 条纠正`]
  ];
  put("key-numbers",...cards.map(([label,value,note])=>{const c=el("article","number-card");c.append(el("span","",label),el("strong","",value),el("small","",note));return c;}));
}

function svgChart(points, yKey, maxY) {
  const wrap=el("div","chart-wrap");
  if (!points?.length) {wrap.append(el("p","no-curve","暂无训练记录"));return wrap;}
  const svg=document.createElementNS("http://www.w3.org/2000/svg","svg");
  svg.setAttribute("viewBox","0 0 640 260");svg.setAttribute("role","img");svg.setAttribute("aria-label","训练 loss 随优化步数变化");
  const xs=points.map((p)=>Number(p.step));const ys=points.map((p)=>Number(p[yKey]));
  const lo=Math.min(...ys), hi=maxY||Math.max(...ys), range=Math.max(.01,hi-Math.min(0,lo));
  const point=(p)=>`${54+(Number(p.step)-Math.min(...xs))/Math.max(1,Math.max(...xs)-Math.min(...xs))*540},${216-(Number(p[yKey])-Math.min(0,lo))/range*178}`;
  for (let i=0;i<4;i++) {const line=document.createElementNS(svg.namespaceURI,"line");line.setAttribute("x1","54");line.setAttribute("x2","594");line.setAttribute("y1",String(38+i*59));line.setAttribute("y2",String(38+i*59));line.setAttribute("class","gridline");svg.append(line);}
  const poly=document.createElementNS(svg.namespaceURI,"polyline");poly.setAttribute("points",points.map(point).join(" "));poly.setAttribute("class","loss-line");svg.append(poly);
  points.forEach((p)=>{const circle=document.createElementNS(svg.namespaceURI,"circle");const [x,y]=point(p).split(",");circle.setAttribute("cx",x);circle.setAttribute("cy",y);circle.setAttribute("r","5");circle.setAttribute("class","loss-dot");const title=document.createElementNS(svg.namespaceURI,"title");title.textContent=`第 ${p.step} 步：loss ${p[yKey]}`;circle.append(title);svg.append(circle);});
  wrap.append(svg);const axis=el("div","chart-axis");axis.append(el("span","",`第 ${Math.min(...xs)} 步`),el("span","",`第 ${Math.max(...xs)} 步`));wrap.append(axis);return wrap;
}
function renderResults(s,r) {
  const options=[{name:"本轮 · "+stateText(s?.stage),losses:s?.current_losses||[],current:true},...(s?.history||[]).map((h)=>({...h,current:false}))];
  const select=$("curve-select"), chosen=select.value;
  select.replaceChildren(...options.map((o,i)=>{const x=el("option","",o.name);x.value=String(i);return x;}));
  select.value=chosen && Number(chosen)<options.length?chosen:"0";
  function draw(){const item=options[Number(select.value)]||options[0], first=item.losses[0], last=item.losses.at(-1);put("curve-chart",svgChart(item.losses,"loss"));$("curve-caption").textContent=item.current?(last?`第 ${first.step} 步 ${Number(first.loss).toFixed(2)} → 第 ${last.step} 步 ${Number(last.loss).toFixed(2)} · 自动更新`:"暂无训练记录"):`历史运行 · ${item.name}`;}
  select.onchange=draw;draw();
  const hist=(s?.history||[]).flatMap((h)=>h.evals.map((e)=>({...e,name:h.name})));
  if (!hist.length) put("eval-chart",el("p","empty","尚无可用评测结果。"));
  else put("eval-chart",...hist.map((e)=>{const box=el("div","eval-row");const title=el("div","eval-title");title.append(el("strong","",`${e.name} · step ${e.step}`),el("span","",`${e.wins30}/${e.tasks} @30 · ${e.wins50}/${e.tasks} @50`));const bar=el("div","eval-bar");const fill=el("i");fill.style.width=`${Math.min(100,Number(e.wins50)/Number(e.tasks)*100)}%`;bar.append(fill);box.append(title,bar);return box;}));
  const d=s?.dataset||{}, f=s?.frontiers||{}, bullets=[];
  if (s?.stage==="failed") bullets.push(`本轮训练已中断，尚无评测；下一步检查运行日志和作业管理器记录。`);
  else if (s?.stage==="training") bullets.push("本轮尚无评测；训练 loss 不能说明任务成功率。");
  if (f.source_failures && d.correction_pages) bullets.push(`${fmt(f.source_failures)} 条失败轨迹产生 ${fmt(d.correction_pages)} 个纠正点；这两个数不能相除当作覆盖率。`);
  if (hist.length) bullets.push("历史 checkpoint 的成功数波动较大。本轮先跑完 Valid-Seen，再决定是否保留新策略。");
  put("diagnosis",...bullets.map((b)=>el("p","diagnostic-line",b)));
}

function renderData(s) {
  const f=s?.frontiers||{},d=s?.dataset||{};
  const steps=[["原始轨迹",f.source_rollouts],["失败轨迹",f.source_failures],["比较点",f.groups],["实际执行的分支",f.branch_episodes],["纠正点",d.correction_pages],["总训练行",d.rows]];
  put("data-funnel",...steps.map(([name,num],i)=>{const box=el("div","funnel-step");box.append(el("span","funnel-index",String(i+1).padStart(2,"0")),el("span","",name),el("strong","",fmt(num)));return box;}));
  const family=d.correction_families||{};const maximum=Math.max(1,...Object.values(family));
  put("family-bars",...Object.entries(family).map(([name,n])=>{const box=el("div","family-row");const title=el("div","family-title");title.append(el("span","",familyNames[name]||name),el("strong","",fmt(n)));const bar=el("div","family-bar"),fill=el("i");fill.style.width=`${Number(n)/maximum*100}%`;bar.append(fill);box.append(title,bar);return box;}));
  const ex=d&&s.training_example||{};const target=ex.target?.content||"—";
  const sample=el("div","sample");sample.append(row("纠正动作",target),row("原始错误动作",ex.rejected||"—"),row("标签类型",classNames[ex.learnability_class]||ex.learnability_class||"—"),row("正例集合",(ex.positive_actions||[]).join(" · ")||"—"));
  const button=el("button","text-button","查看训练输入");button.onclick=()=>openSample(ex);sample.append(button);put("training-example",sample);
}

function stageValue(s,i) {const f=s?.frontiers||{},d=s?.dataset||{};return [f.source_rollouts,f.groups,f.candidate_origins?.public_context_teacher,f.branch_episodes,d.correction_pages,(s?.current_losses||[]).length][i];}
function stageValueText(s,i) {return `${fmt(stageValue(s,i))} ${["条轨迹","个比较点","个教师候选","次分支执行","个纠正点","个训练点"][i]}`;}
function renderPipeline(s) {
  put("pipeline",...stages.map((stage,i)=>{const button=el("button",`pipeline-node ${selectedStage===i?"selected":""}`);button.type="button";button.setAttribute("role","listitem");button.append(el("span","pipeline-num",String(i+1).padStart(2,"0")),el("strong","",stage.title),el("small","",stage.short),el("em","",stageValueText(s,i)));button.onclick=()=>{selectedStage=i;renderPipeline(s);};return button;}));
  const stage=stages[selectedStage];const detail=el("div","stage-inner");detail.append(el("h3","",stage.title),row("输入",stage.input),row("产物",stage.output),row("本轮数量",stageValueText(s,selectedStage)));
  if(selectedStage===2) detail.append(el("p","caption","原始教师对话未保存在实验产物中；可查看建议动作和证据摘要。"));
  if(selectedStage===3) detail.append(el("p","caption","原始动作与替代动作从同一状态继续执行，比较实际后果。"));
  if(selectedStage===5) detail.append(el("p","caption","当前有 loss 和评测记录，未记录逐步梯度。"));
  put("stage-detail",detail);
}

async function chooseTrace(id) {
  selectedTrace=id;trace=null;
  put("call-list",el("p","empty","正在读取真实调用记录…"));
  try {const response=await fetch(`/api/trace/${encodeURIComponent(id)}`,{cache:"no-store"});if(!response.ok)throw new Error(`HTTP ${response.status}`);trace=await response.json();renderTrace();}
  catch(error){put("call-list",el("p","empty",`调用记录不可用：${error.message}`));}
}
function renderTraceBrowser(s) {
  const list=s?.trace_index||[];$("trace-count").textContent=`${list.length} 条`;
  if(!list.length){put("trace-list",el("p","empty","本轮还没有可复查的纠正样例。"));return;}
  put("trace-list",...list.map((item)=>{const button=el("button",`trace-option ${selectedTrace===item.id?"selected":""}`);button.type="button";button.append(el("strong","",familyNames[item.family]||item.family),el("small","",`${item.calls} 条调用记录`));button.onclick=()=>{chooseTrace(item.id);renderTraceBrowser(s);};return button;}));
  if(!selectedTrace || !list.some((x)=>x.id===selectedTrace)) chooseTrace(list[0].id);
}
function renderTrace() {
  if(!trace)return;
  const task=(trace.task_id||"").split("/").find((part)=>part.startsWith(`${trace.family}-`))||trace.task_id||"—";
  const heading=el("div","trace-head");heading.append(el("h3","",familyNames[trace.family]||trace.family),el("p","",`任务 ${task} · 原动作：${trace.source_action||"—"}`));put("trace-heading",heading);
  put("branches",...trace.candidate_summaries.map((b)=>{const box=el("div",`branch-chip ${b.factual?"factual":b.terminal?"winning":""}`);box.append(el("small","",b.factual?"原始动作":originNames[b.origin]||b.origin||"候选"),el("strong","",b.action||"—"),el("span","",b.terminal?"完成任务":`${b.steps} 步 · ${b.task_predicates?.length||0} 个任务谓词`));return box;}));
  let previous="";const nodes=[];
  for(const call of trace.nodes){if(call.phase!==previous){nodes.push(el("h4","phase-title",call.phase));previous=call.phase;}const button=el("button","call-node");button.type="button";button.append(el("span","call-no",String(call.id).padStart(2,"0")),el("span","call-actor",call.actor),el("strong","",call.output||"无输出"),el("span","call-open","查看记录 ↗"));button.onclick=()=>openCall(call);nodes.push(button);}
  nodes.push(el("p","caption","输入由环境记录重建；完整 API 请求未保存。"));
  if(trace.truncated) nodes.push(el("p","caption","这是有界预览；部分后续调用未复制到页面，原始文件仍在实验主机。"));
  put("call-list",...nodes);
}
function dialogSection(title,value) {const section=el("section","dialog-section");section.append(el("h3","",title),el("pre","",value||"未记录"));return section;}
function openCall(call) {
  $("dialog-title").textContent=`${call.phase} · ${call.actor} · 第 ${call.number} 次`;
  const parts=[dialogSection("当步公开输入 / 环境上下文",call.input),dialogSection("模型输出 / 采取的动作",call.output),dialogSection("动作后的环境反馈",call.observation)];
  if(call.usage?.total_tokens)parts.push(el("p","caption",`本次 token 用量：${fmt(call.usage.total_tokens)}`));
  if(call.prompt_available===false)parts.push(el("p","warning","原始教师 prompt/response 未被保存；此处只有审计摘要。"));
  put("dialog-body",...parts);$("call-dialog").hidden=false;$("dialog-backdrop").hidden=false;
}
function openSample(ex) {$("dialog-title").textContent="真实训练样本 · messages";put("dialog-body",...(ex.messages||[]).map((m)=>dialogSection(m.role||"message",m.content)));$("call-dialog").hidden=false;$("dialog-backdrop").hidden=false;}
function closeDialog() {$("call-dialog").hidden=true;$("dialog-backdrop").hidden=true;}
function renderOps(s,r) {
  const box=el("div");box.append(row("当前阶段",stateText(s?.stage||r?.stage)),row("运行状态",r?.status||"未知"),row("实验主机",r?.host||"—"),row("数据目录",s?.artifact_paths?.dataset||"—"),row("运行日志",s?.artifact_paths?.train_log||"—"));
  if(r?.reason)box.append(row("最近记录",r.reason));
  const agents=(current.agents||[]).filter((a)=>a.project==="nirvana");agents.forEach((a)=>box.append(row(a.name||a.id,`${a.task||""} · ${age(a.observed_at)}`)));
  put("ops-info",box);
}
async function refresh() {
  try {const response=await fetch("/api/snapshot",{cache:"no-store"});if(!response.ok)throw new Error(`HTTP ${response.status}`);current=await response.json();const s=study(),r=run();renderHero(s,r);renderResults(s,r);renderData(s);renderPipeline(s);renderTraceBrowser(s);renderOps(s,r);}
  catch(error){$("connection").className="connection disconnected";$("connection").textContent=`无法读取研究状态：${error.message}`;}
}
document.querySelectorAll(".tab").forEach((button)=>button.addEventListener("click",()=>showTab(button.dataset.tab)));
showTab(selectedTab);
$("close-dialog").addEventListener("click",closeDialog);$("dialog-backdrop").addEventListener("click",closeDialog);document.addEventListener("keydown",(e)=>{if(e.key==="Escape")closeDialog();});
refresh();setInterval(refresh,15000);
