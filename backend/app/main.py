from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.routers.assistant import router as assistant_router
from app.routers.system import router as system_router

app = FastAPI(title=settings.project_name)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(system_router)
app.include_router(system_router, prefix=settings.api_prefix)
app.include_router(assistant_router)
app.include_router(assistant_router, prefix=settings.api_prefix)
