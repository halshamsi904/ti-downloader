from __future__ import annotations
import os, re, time, uuid, shutil, threading
from pathlib import Path
from collections import defaultdict, deque
from urllib.parse import urlparse
from typing import Literal
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask
from pydantic import BaseModel, HttpUrl, field_validator
import yt_dlp

TEMP_DIR=Path(os.getenv("TI_TEMP_DIR","/tmp/ti-downloader")); TEMP_DIR.mkdir(parents=True,exist_ok=True)
ALLOWED_HOSTS={"youtube.com","www.youtube.com","m.youtube.com","youtu.be","vimeo.com","www.vimeo.com","player.vimeo.com","dailymotion.com","www.dailymotion.com","dai.ly","archive.org","www.archive.org"}
CORS_ORIGINS=[x.strip() for x in os.getenv("CORS_ORIGINS","http://localhost:5500,http://127.0.0.1:5500").split(",") if x.strip()]
app=FastAPI(title="TI Downloader API",version="0.1.0")
app.add_middleware(CORSMiddleware,allow_origins=CORS_ORIGINS,allow_credentials=False,allow_methods=["GET","POST"],allow_headers=["Content-Type"])
jobs_lock=threading.Lock(); active_jobs=0; MAX_ACTIVE_JOBS=int(os.getenv("TI_MAX_ACTIVE_JOBS","2"))
rate_lock=threading.Lock(); requests_by_ip:dict[str,deque[float]]=defaultdict(deque); RATE_LIMIT_PER_HOUR=int(os.getenv("TI_RATE_LIMIT_PER_HOUR","15"))
class URLRequest(BaseModel):
 url:HttpUrl
 @field_validator("url")
 @classmethod
 def validate_url(cls,value:HttpUrl):
  parsed=urlparse(str(value))
  if parsed.scheme!="https": raise ValueError("Only HTTPS links are accepted.")
  host=(parsed.hostname or "").lower()
  if host not in ALLOWED_HOSTS: raise ValueError("This website is not currently supported by TI.")
  if parsed.username or parsed.password: raise ValueError("Links containing embedded credentials are not accepted.")
  return value
class DownloadRequest(URLRequest):
 format:Literal["video","audio"]="video"
 quality:Literal["best","2160","1440","1080","720","480","360"]="best"
def check_rate_limit(request:Request):
 ip=request.client.host if request.client else "unknown"; now=time.time()
 with rate_lock:
  bucket=requests_by_ip[ip]
  while bucket and now-bucket[0]>3600: bucket.popleft()
  if len(bucket)>=RATE_LIMIT_PER_HOUR: raise HTTPException(429,"Rate limit reached. Please try again later.")
  bucket.append(now)
def safe_title(title:str)->str:
 title=re.sub(r'[\\/:*?"<>|]+',"_",title or "video"); title=re.sub(r"\s+"," ",title).strip(); return title[:100] or "video"
def ydl_base_options(): return {"quiet":True,"no_warnings":True,"noplaylist":True,"socket_timeout":20,"retries":2,"fragment_retries":2,"restrictfilenames":True,"ignoreerrors":False}
@app.get("/health")
def health(): return {"status":"ok","service":"TI Downloader API"}
@app.post("/api/info")
def get_info(payload:URLRequest,request:Request):
 check_rate_limit(request); opts={**ydl_base_options(),"skip_download":True}
 try:
  with yt_dlp.YoutubeDL(opts) as ydl: info=ydl.extract_info(str(payload.url),download=False)
  if not info: raise ValueError("No video information returned.")
  formats=[]; seen=set()
  for fmt in info.get("formats",[]):
   if not fmt.get("url") or fmt.get("vcodec")=="none": continue
   height=fmt.get("height")
   if height:
    label=f"{height}p"
    if label not in seen: formats.append({"height":height,"label":label}); seen.add(label)
  formats.sort(key=lambda x:x["height"],reverse=True)
  return {"id":info.get("id"),"title":safe_title(info.get("title","Video")),"thumbnail":info.get("thumbnail"),"duration":info.get("duration"),"uploader":info.get("uploader"),"formats":formats}
 except HTTPException: raise
 except Exception as exc: raise HTTPException(422,f"Could not read this video: {str(exc)[:220]}")
@app.post("/api/download")
def download(payload:DownloadRequest,request:Request):
 global active_jobs
 check_rate_limit(request)
 with jobs_lock:
  if active_jobs>=MAX_ACTIVE_JOBS: raise HTTPException(503,"TI is busy right now. Please retry in a moment.")
  active_jobs+=1
 job_dir=TEMP_DIR/uuid.uuid4().hex; job_dir.mkdir(parents=True,exist_ok=True)
 try:
  if payload.format=="audio":
   opts={**ydl_base_options(),"format":"bestaudio/best","outtmpl":str(job_dir/"%(title).100B.%(ext)s"),"postprocessors":[{"key":"FFmpegExtractAudio","preferredcodec":"mp3","preferredquality":"192"}]}
  else:
   height=payload.quality; fmt="bestvideo+bestaudio/best"
   if height!="best": fmt=f"bestvideo[height<={height}]+bestaudio/best[height<={height}]/best"
   opts={**ydl_base_options(),"format":fmt,"merge_output_format":"mp4","outtmpl":str(job_dir/"%(title).100B.%(ext)s")}
  with yt_dlp.YoutubeDL(opts) as ydl: ydl.download([str(payload.url)])
  candidates=[p for p in job_dir.iterdir() if p.is_file() and p.stat().st_size>0]
  if not candidates: raise RuntimeError("The source did not produce a downloadable file.")
  output=max(candidates,key=lambda p:p.stat().st_size)
  def cleanup(path:Path):
   try: shutil.rmtree(path,ignore_errors=True)
   finally:
    global active_jobs
    with jobs_lock: active_jobs=max(0,active_jobs-1)
  return FileResponse(output,filename=safe_title(output.stem)+output.suffix,media_type="audio/mpeg" if output.suffix.lower()==".mp3" else "video/mp4",background=BackgroundTask(cleanup,job_dir),headers={"Cache-Control":"no-store"})
 except Exception as exc:
  shutil.rmtree(job_dir,ignore_errors=True)
  with jobs_lock: active_jobs=max(0,active_jobs-1)
  raise HTTPException(422,f"Download failed: {str(exc)[:220]}")
