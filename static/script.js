const $ = (id) => document.getElementById(id);
let currentAnalysisId = null;
let chartInstances = {};

function showError(message) {
  $("uploadError").textContent = message;
  $("uploadError").classList.remove("hidden");
}
function clearError() { $("uploadError").classList.add("hidden"); }
function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, ch => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[ch]));
}
function fmt(value) { return Number(value || 0).toLocaleString("en-IN"); }
function renderStats(o) {
  const items = [
    ["Total records", o.rows, "Rows in this dataset"],
    ["Data fields", o.columns, "Columns detected"],
    ["Missing cells", o.missing_cells, "Blank or null values"],
    ["Potential matches", o.duplicate_rows, "Matching records after ignoring ID fields"]
  ];
  $("statGrid").innerHTML = items.map(([label,value,foot]) =>
    `<div class="stat-card"><div class="stat-label">${label}</div><div class="stat-value">${fmt(value)}</div><div class="stat-foot">${foot}</div></div>`).join("");
}
function renderScore(score) {
  $("overallScore").textContent = score.overall;
  const ring = $("scoreRing");
  ring.style.background = `conic-gradient(#4773ce ${score.overall*3.6}deg,#edf1f6 0deg)`;
  const label = score.overall >= 90 ? "Strong data foundation" : score.overall >= 75 ? "Good starting point" : score.overall >= 55 ? "Some work needed" : "Needs careful review";
  $("scoreLabel").textContent = label;
  $("scoreDescription").textContent = "Use the findings below to understand what is affecting this score and where to focus first.";
  const names = {completeness:"Completeness",uniqueness:"Uniqueness",validity:"Validity",consistency:"Consistency"};
  $("dimensionList").innerHTML = Object.entries(score.dimensions).map(([key,value]) =>
    `<div class="dimension-row"><span>${names[key]}</span><div class="dim-track"><div class="dim-fill" style="width:${value}%"></div></div><b>${value}%</b></div>`).join("");
}
function renderColumns(columns) {
  $("columnCount").textContent = `${columns.length} fields`;
  $("columnTable").innerHTML = columns.map(c =>
    `<tr><td>${escapeHtml(c.name)}</td><td>${escapeHtml(c.type)}</td><td>${fmt(c.missing)}</td><td>${fmt(c.unique)}</td></tr>`).join("");
}
function renderPreview(preview) {
  $("previewHead").innerHTML = `<tr>${preview.headers.map(h=>`<th>${escapeHtml(h)}</th>`).join("")}</tr>`;
  $("previewBody").innerHTML = preview.rows.map(row =>
    `<tr>${row.map(v=>`<td title="${escapeHtml(v)}">${escapeHtml(v === null ? "—" : v)}</td>`).join("")}</tr>`).join("");
}
function renderIssues(issues) {
  $("issueTotal").textContent = `${issues.length} finding${issues.length===1?"":"s"}`;
  if (!issues.length) {
    $("issuesList").innerHTML = `<div class="empty-state">No issues were detected by the checks included in this review. This is a positive signal, though it does not guarantee that every value is correct for your business context.</div>`;
    return;
  }
  $("issuesList").innerHTML = issues.map(issue => {
    const sev = issue.severity.toLowerCase();
    return `<article class="issue-card"><span class="issue-marker ${sev}"></span><div><div><span class="issue-title">${escapeHtml(issue.type)}</span><span class="issue-meta">${escapeHtml(issue.column)} · ${escapeHtml(issue.severity)} priority</span></div><p class="issue-detail">${escapeHtml(issue.detail)}</p><p class="issue-recommend">Suggested next step: ${escapeHtml(issue.recommendation)}</p></div><span class="issue-count">${fmt(issue.count)}</span></article>`;
  }).join("");
}
function destroyCharts() { Object.values(chartInstances).forEach(c=>c.destroy()); chartInstances={}; }
function renderCharts(charts) {
  if (!window.Chart) return;
  destroyCharts();
  const common = {responsive:true,maintainAspectRatio:false,plugins:{legend:{labels:{usePointStyle:true,boxWidth:7,font:{family:"DM Sans",size:10},color:"#6f7d90"}}}};
  const missing = charts.missing || [];
  chartInstances.missing = new Chart($("missingChart"), {
    type:"bar",data:{labels:missing.map(x=>x.column),datasets:[{data:missing.map(x=>x.count),backgroundColor:"#7895d2",borderRadius:5,maxBarThickness:30}]},
    options:{...common,indexAxis:"y",plugins:{legend:{display:false}},scales:{x:{beginAtZero:true,grid:{color:"#edf0f5"},ticks:{precision:0}},y:{grid:{display:false}}}}
  });
  const rec = charts.records;
  chartInstances.records = new Chart($("recordsChart"), {
    type:"doughnut",data:{labels:["Other records","Potential matches"],datasets:[{data:[rec.unique,rec.duplicate],backgroundColor:["#5a83ce","#e4a65b"],borderWidth:0,hoverOffset:4}]},
    options:{...common,cutout:"72%"}
  });
  const distributions = charts.distributions || {};
  const select = $("distributionSelect");
  select.innerHTML = Object.keys(distributions).map(k=>`<option value="${escapeHtml(k)}">${escapeHtml(k)}</option>`).join("");
  const drawDistribution = () => {
    if (chartInstances.distribution) chartInstances.distribution.destroy();
    const key = select.value;
    const data = distributions[key];
    $("distributionSubtitle").textContent = key ? `Frequency of values in ${key}.` : "No numeric columns available for a histogram.";
    if (!data) return;
    chartInstances.distribution = new Chart($("distributionChart"), {
      type:"bar",data:{labels:data.labels,datasets:[{label:"Records",data:data.counts,backgroundColor:"#7895d2",borderRadius:5,maxBarThickness:42}]},
      options:{...common,plugins:{legend:{display:false}},scales:{x:{grid:{display:false},ticks:{maxRotation:0,minRotation:0}},y:{beginAtZero:true,grid:{color:"#edf0f5"},ticks:{precision:0}}}}
    });
  };
  select.onchange=drawDistribution;
  drawDistribution();
}
function displayAnalysis(data) {
  currentAnalysisId = data.analysis_id;
  $("analysedFile").textContent = `${data.filename} · analysis #${data.analysis_id}`;
  renderStats(data.overview); renderScore(data.score); renderColumns(data.columns);
  renderPreview(data.preview); renderIssues(data.issues); renderCharts(data.charts);
  $("results").classList.remove("hidden");
  $("cleanResult").classList.add("hidden");
  $("results").scrollIntoView({behavior:"smooth",block:"start"});
}
$("fileInput").addEventListener("change", () => {
  const file = $("fileInput").files[0];
  $("filePrompt").innerHTML = file ? `<b>${escapeHtml(file.name)}</b>` : `Drop your dataset here, or <em>browse files</em>`;
  $("fileSub").textContent = file ? `${(file.size/1024/1024).toFixed(2)} MB · Ready to analyse` : "CSV, XLSX or XLS · Your original file is never modified";
  $("analyseBtn").disabled = !file;
  clearError();
});
$("dropZone").addEventListener("dragover", e=>{e.preventDefault();$("dropZone").classList.add("dragover");});
$("dropZone").addEventListener("dragleave", ()=> $("dropZone").classList.remove("dragover"));
$("dropZone").addEventListener("drop", e=>{
  e.preventDefault(); $("dropZone").classList.remove("dragover");
  const file=e.dataTransfer.files[0]; if(!file)return;
  const transfer=new DataTransfer(); transfer.items.add(file); $("fileInput").files=transfer.files; $("fileInput").dispatchEvent(new Event("change"));
});
$("uploadForm").addEventListener("submit", async e=>{
  e.preventDefault(); clearError();
  const file=$("fileInput").files[0]; if(!file)return;
  $("progressWrap").classList.remove("hidden"); $("analyseBtn").disabled=true;
  try{
    const body=new FormData();body.append("file",file);
    const response=await fetch("/api/analyze",{method:"POST",body});
    const data=await response.json();
    if(!response.ok)throw new Error(data.error||"Analysis failed.");
    displayAnalysis(data);
  }catch(err){showError(err.message||"Something went wrong.");}
  finally{$("progressWrap").classList.add("hidden");$("analyseBtn").disabled=!$("fileInput").files[0];}
});
$("newAnalysisBtn").addEventListener("click",()=>{$("uploadSection").scrollIntoView({behavior:"smooth"});});
$("cleanBtn").addEventListener("click",async()=>{
  if(!currentAnalysisId)return;
  $("cleanBtn").disabled=true;$("cleanBtn").textContent="Preparing…";
  try{
    const operations={trim_whitespace:$("trimWhitespace").checked,remove_duplicates:$("removeDuplicates").checked,fill_missing:$("fillMissing").value};
    const response=await fetch(`/api/clean/${currentAnalysisId}`,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({operations})});
    const data=await response.json();if(!response.ok)throw new Error(data.error||"Cleaning failed.");
    $("cleanResult").innerHTML=`<strong>Cleaned copy ready.</strong> ${escapeHtml(data.summary.join(" "))}<br><a href="${data.download_url}">Download ${escapeHtml(data.download_name || "cleaned dataset")} ↓</a>`;
    $("cleanResult").classList.remove("hidden");
  }catch(err){$("cleanResult").textContent=err.message;$("cleanResult").classList.remove("hidden");}
  finally{$("cleanBtn").disabled=false;$("cleanBtn").innerHTML='Create cleaned copy <span>→</span>';}
});
$("reportBtn").addEventListener("click",()=>{if(currentAnalysisId)window.location.href=`/api/report/${currentAnalysisId}`;});
$("historyBtn").addEventListener("click",async()=>{
  $("historyModal").classList.remove("hidden");$("historyContent").innerHTML='<p class="muted">Loading history…</p>';
  try{
    const r=await fetch("/api/history");const d=await r.json();
    if(!d.history.length){$("historyContent").innerHTML='<p class="muted">No analyses yet. Upload a dataset to create your first entry.</p>';return;}
    $("historyContent").innerHTML=d.history.map(x=>`<div class="history-item"><div><strong>${escapeHtml(x.filename)}</strong><small>${escapeHtml(new Date(x.analysed_at).toLocaleString())} · ${fmt(x.row_count)} rows · ${x.column_count} columns</small></div><span class="history-score">${x.score}/100</span></div>`).join("");
  }catch{$("historyContent").innerHTML='<p class="muted">History could not be loaded.</p>';}
});
$("closeHistory").addEventListener("click",()=>$("historyModal").classList.add("hidden"));
$("historyModal").addEventListener("click",e=>{if(e.target===$("historyModal"))$("historyModal").classList.add("hidden");});
