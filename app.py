"""เว็บแดชบอร์ด: python app.py แล้วเปิด http://localhost:8000"""
import threading
import uuid
from datetime import datetime
from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from bot import config, pipeline, trends, agent

app = FastAPI(title="AI Reels Bot")
app.mount("/videos", StaticFiles(directory=config.OUTPUT_DIR), name="videos")


class RunReq(BaseModel):
    topic: str | None = None
    publish: bool = False


class PubReq(BaseModel):
    video: str
    caption: str


def start_job(topic=None, publish=None) -> str:
    publish = config.AUTO_PUBLISH if publish is None else publish
    job_id = datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:4]
    pipeline.JOBS[job_id] = {"id": job_id, "status": "running", "log": [], "result": None,
                             "topic": topic}
    threading.Thread(target=agent.run_agent, args=(job_id, topic, publish), daemon=True).start()
    return job_id


@app.get("/")
def index():
    return FileResponse(config.BASE_DIR / "static" / "index.html")


@app.get("/api/trends")
def api_trends():
    return trends.get_trends()


@app.post("/api/run")
def api_run(req: RunReq):
    return {"job_id": start_job(req.topic or None, req.publish)}


@app.get("/api/jobs")
def api_jobs():
    return sorted(pipeline.JOBS.values(), key=lambda j: j["id"], reverse=True)


@app.get("/api/history")
def api_history():
    return list(reversed(pipeline.load_history()))


@app.post("/api/publish")
def api_publish(req: PubReq):
    try:
        return pipeline.publish_existing(req.video, req.caption)
    except Exception as e:
        raise HTTPException(400, str(e))


@app.get("/api/config")
def api_config():
    return {"auto_publish": config.AUTO_PUBLISH, "schedule": config.SCHEDULE_HOURS,
            "keys": {"claude": bool(config.ANTHROPIC_API_KEY), "footage": bool(config.PIXABAY_API_KEY or config.PEXELS_API_KEY),
                     "facebook": bool(config.FB_PAGE_ID and config.FB_PAGE_TOKEN),
                     "youtube": bool(config.YOUTUBE_API_KEY)}}


# ตั้งเวลาให้ทำเองอัตโนมัติ เช่น SCHEDULE_HOURS=09:00,18:30
scheduler = BackgroundScheduler(timezone="Asia/Bangkok")
for hm in config.SCHEDULE_HOURS:
    h, m = hm.split(":")
    scheduler.add_job(start_job, "cron", hour=int(h), minute=int(m))
scheduler.start()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
