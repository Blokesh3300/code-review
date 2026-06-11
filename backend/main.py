import os
from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse, HTMLResponse
from dotenv import load_dotenv

# Load env variables before importing local modules
load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), ".env"))

from backend.utils.logger import logger
from backend.routes import review, rewrite, upload, analyze, chat, video, rag, report, auth, keys, repo

app = FastAPI(
    title="AI Code Review & Rewrite Agent API",
    description="Production-ready API for reviewing and rewriting code snippets using Groq and Gemini APIs",
    version="1.0.0"
)

# CORS middleware configuration
allowed_origins_raw = os.getenv("ALLOWED_ORIGINS", "*")
allowed_origins = [o.strip() for o in allowed_origins_raw.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True if allowed_origins != ["*"] else False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Request profiling middleware to monitor and log slow API endpoints (>500ms)
import time

@app.middleware("http")
async def log_slow_requests(request: Request, call_next):
    start_time = time.perf_counter()
    response = await call_next(request)
    process_time = time.perf_counter() - start_time
    if process_time > 0.5:  # 500ms
        logger.warning(f"SLOW ENDPOINT DETECTED: {request.method} {request.url.path} took {process_time:.4f}s")
    return response

# Include API Routers
app.include_router(auth.router)
app.include_router(keys.router)
app.include_router(review.router)
app.include_router(rewrite.router)
app.include_router(upload.router)
app.include_router(analyze.router)
app.include_router(chat.router)
app.include_router(video.router)
app.include_router(rag.router)
app.include_router(repo.router)
app.include_router(report.router)

# Database table creation on startup
@app.on_event("startup")
async def on_startup():
    # Enforce production safety configuration checks
    if os.getenv("ENV_MODE", "development").lower() == "production":
        jwt_sec = os.getenv("JWT_SECRET", "super-secret-key-change-in-production")
        enc_key = os.getenv("ENCRYPTION_KEY", "eX96vMv0BfU1D4Qx9Rz-67_B4N2wL4G27n9A6g4V5U4=")
        
        if jwt_sec == "super-secret-key-change-in-production":
            logger.critical("PRODUCTION REJECTED: JWT_SECRET must be configured with a secure custom value.")
            raise RuntimeError("Insecure JWT_SECRET config in production.")
            
        if enc_key == "eX96vMv0BfU1D4Qx9Rz-67_B4N2wL4G27n9A6g4V5U4=":
            logger.critical("PRODUCTION REJECTED: ENCRYPTION_KEY must be configured with a secure custom value.")
            raise RuntimeError("Insecure ENCRYPTION_KEY config in production.")
            
        db_url = os.getenv("DATABASE_URL", "")
        if not db_url or "sqlite" in db_url:
            logger.critical("PRODUCTION REJECTED: PostgreSQL database URL must be used in production mode.")
            raise RuntimeError("Insecure Database configuration in production.")
            
        smtp_host = os.getenv("SMTP_HOST")
        smtp_port = os.getenv("SMTP_PORT")
        smtp_user = os.getenv("SMTP_USER")
        smtp_pass = os.getenv("SMTP_PASSWORD")
        if not (smtp_host and smtp_port and smtp_user and smtp_pass):
            logger.critical("PRODUCTION REJECTED: SMTP settings (SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD) must be configured in production.")
            raise RuntimeError("Missing/invalid SMTP configuration in production.")

    from backend.utils.db import engine, Base, run_db_migrations
    import backend.models.database  # Import models to ensure they register on Base
    logger.info("Initializing database tables on startup...")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database tables initialization completed.")
    logger.info("Running auth schema migrations...")
    await run_db_migrations(engine)
    logger.info("Auth schema migrations completed.")

# Mount frontend files
frontend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "frontend"))
css_dir = os.path.join(frontend_dir, "css")
js_dir = os.path.join(frontend_dir, "js")

# Serve UI static files
if os.path.isdir(css_dir):
    app.mount("/css", StaticFiles(directory=css_dir), name="css")
if os.path.isdir(js_dir):
    app.mount("/js", StaticFiles(directory=js_dir), name="js")

@app.get("/")
async def read_index():
    index_path = os.path.join(frontend_dir, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return HTMLResponse(content="<h1>AI Code Review Agent UI Not Found</h1>", status_code=404)

# Global Exception Handlers
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    logger.error(f"HTTP error {exc.status_code}: {exc.detail} on path {request.url.path}")
    return JSONResponse(
        status_code=exc.status_code,
        content={"success": False, "detail": exc.detail}
    )

@app.exception_handler(Exception)
async def generic_exception_handler(request: Request, exc: Exception):
    logger.critical(f"Unhandled server error: {str(exc)} on path {request.url.path}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"success": False, "detail": "An internal server error occurred."}
    )

if __name__ == "__main__":
    import uvicorn
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "8000"))
    
    logger.info(f"Starting server on http://{host}:{port}")
    uvicorn.run("backend.main:app", host=host, port=port, reload=True)
