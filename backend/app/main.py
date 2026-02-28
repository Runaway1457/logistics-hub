"""
FastAPI application entry point.
"""
import time
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError

from app.core.config import settings
from app.core.database import init_db
from app.core.exceptions import LogisticsException
from app.core.logging import configure_logging, get_logger, set_request_id
from app.api.v1 import api_router
from app.services.scheduler import start_scheduler, stop_scheduler

# Configure logging
configure_logging()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator:
    """Application lifespan handler."""
    logger.info("Starting up application...")
    logger.info(f"Version: {settings.app_version}")
    logger.info(f"ORCHESTRATION_ENABLED: {settings.orchestration_enabled}")
    logger.info(f"OSRM_ENABLED: {settings.osrm_enabled}")

    # Initialize database
    init_db()
    logger.info("Database initialized")

    # Start scheduler if orchestration is enabled
    start_scheduler()

    yield

    # Cleanup
    logger.info("Shutting down application...")
    stop_scheduler()


# Create FastAPI application
app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="""
# HUB de Logística Inteligente para Micro-Distribuição (V2)

Sistema de otimização de rotas de entrega com suporte a:
- CVRPTW (Vehicle Routing Problem with Time Windows and Capacity)
- Múltiplos veículos (motos e vans)
- Janelas de tempo com SLA por cliente
- Reotimização dinâmica com scheduler
- Rastreamento GPS
- KPIs em tempo real
- Multi-canal de ingestão com deduplicação
- OSRM opcional para rotas reais

## Perfis de Usuário
- **Dispatcher**: Gerencia pedidos, veículos e otimização
- **Driver**: Executa rotas e reporta status

## Fluxo Principal
1. Criar/importar pedidos (Orders/Ingest)
2. Cadastrar veículos (Vehicles)
3. Executar otimização (Optimize)
4. Ativar plano de rota
5. Acompanhar execução (Driver Events/GPS)
6. Analisar KPIs

## Orquestação Automática (V2)
- Scheduler a cada N segundos (configurável)
- Gatilhos por eventos de ingestão
- Threshold de ganho mínimo para reotimização

## Endpoints de Driver (V2)
- GET /api/v1/driver/me/route - Rota do motorista
- POST /api/v1/driver/me/events - Eventos de execução
- POST /api/v1/driver/me/gps - Pings GPS
    """,
    openapi_url="/api/openapi.json",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify actual origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Request ID middleware
@app.middleware("http")
async def add_request_id(request: Request, call_next):
    """Add request ID to all requests for tracing."""
    import uuid
    request_id = str(uuid.uuid4())[:8]
    set_request_id(request_id)

    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    return response


# Request logging middleware
@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Log all requests with timing."""
    start_time = time.time()

    logger.info(
        f"Request started: {request.method} {request.url.path}",
        extra={"method": request.method, "path": request.url.path}
    )

    response = await call_next(request)

    process_time = time.time() - start_time
    logger.info(
        f"Request completed: {request.method} {request.url.path} "
        f"- {response.status_code} in {process_time:.3f}s",
        extra={
            "method": request.method,
            "path": request.url.path,
            "status_code": response.status_code,
            "process_time": process_time
        }
    )

    response.headers["X-Process-Time"] = f"{process_time:.3f}"
    return response


# Exception handlers
@app.exception_handler(LogisticsException)
async def logistics_exception_handler(request: Request, exc: LogisticsException):
    """Handle custom logistics exceptions."""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "detail": exc.message,
            "code": exc.__class__.__name__,
            "details": exc.details
        }
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Handle validation errors."""
    errors = []
    for error in exc.errors():
        errors.append({
            "field": ".".join(str(loc) for loc in error["loc"]),
            "message": error["msg"],
            "type": error["type"]
        })

    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "detail": "Validation error",
            "errors": errors
        }
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """Handle unexpected exceptions."""
    logger.exception(f"Unexpected error: {exc}")
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "detail": "Internal server error",
            "error": str(exc) if settings.debug else "An unexpected error occurred"
        }
    )


# Include API router
app.include_router(api_router)


# Health check endpoint
@app.get("/health", tags=["Health"])
async def health_check():
    """Health check endpoint."""
    from app.services.scheduler import is_scheduler_running
    
    return {
        "status": "healthy",
        "version": settings.app_version,
        "environment": "development" if settings.debug else "production",
        "orchestration_enabled": settings.orchestration_enabled,
        "scheduler_running": is_scheduler_running(),
        "osrm_enabled": settings.osrm_enabled
    }


# Root endpoint
@app.get("/", tags=["Root"])
async def root():
    """Root endpoint with API info."""
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "docs": "/docs",
        "redoc": "/redoc",
        "health": "/health"
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True
    )
