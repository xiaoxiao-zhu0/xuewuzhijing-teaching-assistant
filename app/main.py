import os

from fastapi import FastAPI, Depends, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.config import HOST, PORT, BASE_DIR, CORS_ORIGINS, LLM_MODE, EMBEDDING_BACKEND, API_PROFILE
from app.database import init_db, engine
from app.security import get_principal
from app.middleware import DemoLimitsMiddleware
from contextlib import asynccontextmanager
from sqlalchemy import text
from fastapi.responses import FileResponse, JSONResponse
from app.storage import contained_path

@asynccontextmanager
async def lifespan(app):
    init_db()
    from app.services.asset_lifecycle import retry_pending_deletions
    retry_pending_deletions()
    from app.services.courseware_lifecycle import retry_pending_courseware
    retry_pending_courseware()
    from app.services.ppt_preview_tasks import TASK_TYPE
    from app.services.task_service import task_service
    task_service.fail_interrupted_tasks(TASK_TYPE)
    yield


app = FastAPI(
    lifespan=lifespan,
    title="AI教学助手API",
    description="多模态AI互动式教学智能体API",
    version="1.0.0",
)


# Import auth module after init_db to ensure User table is created
from app.routers import auth

# Import other API modules
from app.api import (
    projects,
    case_analysis,
    course,
    courseware,
    dashboard,
    dialogue,
    digital_human,
    export,
    feedback,
    file,
    fusion,
    intent,
    interactive,
    knowledge,
    lesson_plan,
    llm,
    ppt,
    rag,
    simulate_class,
    task,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

app.add_middleware(DemoLimitsMiddleware)

app.include_router(auth.router, prefix="/api", tags=["Authentication"])
app.include_router(projects.router, dependencies=[Depends(get_principal)], prefix="/api", tags=["Preparation Projects"])
app.include_router(llm.router, dependencies=[Depends(get_principal)], prefix="/api", tags=["LLM"])
app.include_router(rag.router, dependencies=[Depends(get_principal)], prefix="/api", tags=["RAG"])
app.include_router(file.router, dependencies=[Depends(get_principal)], prefix="/api", tags=["File"])
app.include_router(intent.router, dependencies=[Depends(get_principal)], prefix="/api", tags=["Intent"])
app.include_router(feedback.router, dependencies=[Depends(get_principal)], prefix="/api", tags=["Feedback"])
app.include_router(fusion.router, dependencies=[Depends(get_principal)], prefix="/api", tags=["Fusion"])
app.include_router(ppt.router, dependencies=[Depends(get_principal)], prefix="/api", tags=["PPT"])
app.include_router(lesson_plan.router, dependencies=[Depends(get_principal)], prefix="/api", tags=["Lesson Plan"])
app.include_router(courseware.router, dependencies=[Depends(get_principal)], prefix="/api", tags=["Courseware"])
app.include_router(export.router, dependencies=[Depends(get_principal)], prefix="/api", tags=["Export"])
app.include_router(task.router, dependencies=[Depends(get_principal)], prefix="/api", tags=["Task"])
app.include_router(digital_human.router, prefix="/api", tags=["Digital Human"])
app.include_router(course.router, dependencies=[Depends(get_principal)], prefix="/api", tags=["Course"])
app.include_router(dialogue.router, dependencies=[Depends(get_principal)], prefix="/api", tags=["Dialogue"])
app.include_router(knowledge.router, dependencies=[Depends(get_principal)], prefix="/api", tags=["Knowledge"])
app.include_router(dashboard.router, dependencies=[Depends(get_principal)], prefix="/api", tags=["Dashboard"])
app.include_router(simulate_class.router, dependencies=[Depends(get_principal)], prefix="/api", tags=["Simulate Class"])
app.include_router(interactive.router, dependencies=[Depends(get_principal)], prefix="/api", tags=["Interactive"])
app.include_router(case_analysis.router, dependencies=[Depends(get_principal)], prefix="/api", tags=["Case Analysis"])

# Generated HTML is authenticated and sandboxed; never mount its directory.
app.add_api_route("/interactive/{filename}", interactive.serve_interactive, methods=["GET"])


@app.get("/health")
def health_check():
    from app.config import DATA_DIR
    import hashlib
    space = hashlib.sha256(str(DATA_DIR).encode()).hexdigest()[:6]
    return {"status": "ok", "mode": LLM_MODE, "api_profile": API_PROFILE, "retrieval": EMBEDDING_BACKEND,
            "space_label": f"本机资料库 · {space}",
            "external_model_calls": LLM_MODE == "api"}


@app.get("/ready")
def readiness_check():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except Exception:
        return JSONResponse({"status": "not_ready", "database": "unavailable"}, status_code=503)
    return {"status": "ready", "database": "ok", "mode": LLM_MODE}


@app.exception_handler(Exception)
async def unexpected_error(request, exc):
    import logging
    logging.getLogger(__name__).error("Unhandled %s on %s", type(exc).__name__, request.url.path)
    return JSONResponse({"detail": "服务暂时不可用，请检查本机运行日志后重试"}, status_code=500)


@app.get("/{frontend_path:path}", include_in_schema=False)
def serve_frontend(frontend_path: str):
    if frontend_path.startswith(("api/", "interactive/")):
        raise HTTPException(404, "接口不存在")
    root = BASE_DIR / "frontend" / "dist"
    candidate = contained_path(root, frontend_path)
    if candidate.is_file():
        return FileResponse(candidate)
    if '.' in frontend_path or not (root / 'index.html').is_file():
        raise HTTPException(404, "页面不存在；请先构建前端或启动前端开发服务")
    return FileResponse(root / 'index.html')


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host=HOST, port=PORT)
