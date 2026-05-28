from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend.app.api.endpoints import router as api_router
from backend.app.core.middleware import PIISanitizationMiddleware

def create_app() -> FastAPI:
    app = FastAPI(
        title="Configuration-Driven Agentic Twin Framework API",
        version="1.0.0",
        description="SOLID-compliant Python engine orchestrating expert digital twins with Zero-Trust guardrails."
    )

    # Enable CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Attach PII Sanitization Middleware (Single Responsibility Principle intercept)
    app.add_middleware(PIISanitizationMiddleware)

    # Mount endpoints
    app.include_router(api_router, prefix="/api")

    return app

app = create_app()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
