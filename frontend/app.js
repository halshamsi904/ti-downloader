const API = (window.TI_CONFIG?.API_BASE || "http://localhost:8000").replace(/\/$/, "");
const $ = (id) => document.getElementById(id);
let currentUrl = "";
function showStatus(message, type = "") { $("status").textContent = message; $("status").className = "status " + type; }
function formatDuration(seconds) { if (!seconds) return "Duration unavailable"; const h=Math.floor(seconds/3600),m=Math.floor((seconds%3600)/60),s=seconds%60; return h? `${h}:${String(m).padStart(2,"0")}:${String(s).padStart(2,"0")}`:`${m}:${String(s).padStart(2,"0")}`; }
async function inspect() {
 const url=$("url").value.trim(); if(!url) return showStatus("Paste a video link first.","error");
 $("inspectBtn").disabled=true; $("result").classList.add("hidden"); showStatus("Checking the link…");
 try { const res=await fetch(`${API}/api/info`,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({url})}); const data=await res.json(); if(!res.ok) throw new Error(data.detail||"Could not inspect this link.");
 currentUrl=url; $("videoTitle").textContent=data.title; $("thumb").src=data.thumbnail||""; $("duration").textContent=formatDuration(data.duration); $("uploader").textContent=data.uploader||"Source";
 const quality=$("quality"); quality.innerHTML='<option value="best">Best available</option>'; (data.formats||[]).forEach(f=>{if(f.height<=2160){const option=document.createElement("option");option.value=String(f.height);option.textContent=f.label;quality.appendChild(option);}});
 $("result").classList.remove("hidden"); showStatus("Video information loaded. Choose your download options.");
 } catch(err){showStatus(err.message||"Something went wrong.","error");} finally{$("inspectBtn").disabled=false;}
}
async function download(){if(!currentUrl)return;const button=$("downloadBtn");button.disabled=true;button.textContent="Preparing download…";showStatus("Preparing your file. Large videos may take a while.");
 try{const res=await fetch(`${API}/api/download`,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({url:currentUrl,format:$("kind").value,quality:$("quality").value})});if(!res.ok){let message="Download failed.";try{const d=await res.json();message=d.detail||message;}catch{}throw new Error(message);}
 const blob=await res.blob(),disposition=res.headers.get("Content-Disposition")||"",match=disposition.match(/filename="?([^\"]+)"?/i),filename=match?match[1]:($("kind").value==="audio"?"ti-audio.mp3":"ti-video.mp4");const objectUrl=URL.createObjectURL(blob);const a=document.createElement("a");a.href=objectUrl;a.download=filename;document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(objectUrl),60000);showStatus("Your download has started.");
 }catch(err){showStatus(err.message||"Download failed.","error");}finally{button.disabled=false;button.innerHTML='Download file <span>↓</span>';}
}
$("inspectBtn").addEventListener("click",inspect);$("downloadBtn").addEventListener("click",download);$("url").addEventListener("keydown",e=>{if(e.key==="Enter")inspect();});
