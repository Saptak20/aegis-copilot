"""AEGIS Triage Agent - FastAPI Application.

This module creates and configures the FastAPI application for the AEGIS Triage Agent.
"""

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError

from .api.routes import router as triage_router
from .api.schemas import ErrorResponse, ErrorDetail


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title="AEGIS Triage Agent API",
        description="API for the AEGIS Triage Agent - complaint classification and triage",
        version="0.1.0",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )

    # Configure CORS for React frontend integration
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # In production, restrict to specific origins
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Global validation exception handler for Pydantic validation errors
    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        """Handle Pydantic validation errors with consistent error format."""
        details = []
        for error in exc.errors():
            field = ".".join(str(loc) for loc in error["loc"])
            details.append({
                "message": error["msg"],
                "code": "VALIDATION_ERROR",
                "field": field
            })
        return JSONResponse(
            status_code=422,
            content={
                "error": "VALIDATION_ERROR",
                "message": "Request validation failed",
                "details": details,
            },
        )

    # Global ValueError handler for business logic errors
    @app.exception_handler(ValueError)
    async def value_error_handler(request: Request, exc: ValueError):
        """Handle ValueError exceptions with consistent error format."""
        error_message = str(exc)
        if "UNCLEAR" in error_message:
            return JSONResponse(
                status_code=422,
                content={
                    "error": "UNCLEAR_CATEGORY",
                    "message": "Cannot classify complaint with approved priority",
                    "details": [{"message": error_message, "code": "UNCLEAR_CATEGORY"}],
                },
            )
        elif "impact scope and severity unknown" in error_message.lower():
            return JSONResponse(
                status_code=422,
                content={
                    "error": "TECHNICAL_UNKNOWN_IMPACT",
                    "message": "Cannot determine technical issue priority from available evidence",
                    "details": [{"message": "Impact scope and severity unknown. Missing information required.", "code": "TECHNICAL_UNKNOWN_IMPACT"}],
                },
            )
        else:
            return JSONResponse(
                status_code=422,
                content={
                    "error": "VALIDATION_ERROR",
                    "message": error_message,
                    "details": [{"message": error_message, "code": "VALIDATION_ERROR"}],
                },
            )

    @app.exception_handler(Exception)
    async def generic_exception_handler(request: Request, exc: Exception):
        """Handle unexpected exceptions."""
        return JSONResponse(
            status_code=500,
            content={
                "error": "INTERNAL_ERROR",
                "message": "An unexpected error occurred during triage processing",
                "details": [{"message": "Internal server error", "code": "INTERNAL_ERROR"}],
            },
        )

    # Include the triage router
    app.include_router(triage_router)

    @app.get("/", include_in_schema=False)
    async def root():
        """Root endpoint redirects to docs."""
        return {"message": "AEGIS Triage Agent API", "docs": "/docs"}

    return app


# Create the app instance
app = create_app()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)