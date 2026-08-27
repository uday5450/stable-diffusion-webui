from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse, HTMLResponse
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from app.routes.blog import router as blog_router
from app.config import logger
import time
import os

app = FastAPI(
    title="AI SEO Blog to Wix Draft Automation API",
    description=(
        "Production-ready Python FastAPI backend that automatically generates SEO-optimized "
        "blog articles using Groq's GPT-OSS 120B model and creates them as DRAFTS in Wix Blog."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# Middleware for timing and logging requests
@app.middleware("http")
async def log_requests(request: Request, call_next):
    start_time = time.time()
    path = request.url.path
    logger.info(f"Incoming request: {request.method} {path}")
    
    response = await call_next(request)
    
    duration = time.time() - start_time
    logger.info(f"Completed request: {request.method} {path} - Status: {response.status_code} - Duration: {duration:.4f}s")
    return response


# Register Routers
app.include_router(blog_router)


# 1. Root Endpoint - Serves visual control panel UI
@app.get("/", response_class=HTMLResponse, tags=["General"])
async def root():
    html_path = os.path.join(os.path.dirname(__file__), "templates", "index.html")
    if os.path.exists(html_path):
        with open(html_path, "r", encoding="utf-8") as f:
            return HTMLResponse(content=f.read())
    return HTMLResponse(content="<h1>AI SEO Blog Control Panel UI Not Found</h1>")


# 2. Health Check Endpoint
@app.get("/health", tags=["General"])
async def health():
    # Basic check, no external API calls as requested
    return {"status": "ok"}


# --- GLOBAL ERROR HANDLING ---

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Handles Pydantic request body validation errors, returning a 400 Bad Request."""
    logger.error(f"Validation error on {request.url.path}: {exc.errors()}")
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={
            "success": False,
            "error": "validation_error",
            "message": "Invalid request body or parameters.",
            "details": exc.errors()
        }
    )

@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    """Handles standard HTTPExceptions, preserving status codes."""
    logger.warning(f"HTTPException on {request.url.path} - Status {exc.status_code}: {exc.detail}")
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "success": False,
            "error": "http_error",
            "message": exc.detail
        }
    )

@app.exception_handler(Exception)
async def generic_exception_handler(request: Request, exc: Exception):
    """Catch-all handler for unexpected internal server errors (500)."""
    logger.exception(f"Unhandled exception occurred on {request.url.path}: {exc}")
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "success": False,
            "error": "internal_server_error",
            "message": "An unexpected error occurred on the server. Please check logs."
        }
    )
