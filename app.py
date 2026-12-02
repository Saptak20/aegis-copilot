"""AEGIS Copilot — FastAPI application entry point."""

import os
import uvicorn
from aegis.api.routes import app


if __name__ == "__main__":
    port = int(os.getenv("PORT", "8000"))
    uvicorn.run("app:app", host="0.0.0.0", port=port, reload=True)