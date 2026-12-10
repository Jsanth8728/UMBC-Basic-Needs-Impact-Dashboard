"""
Function:
    - builds the website and plugs in every feature file
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from starlette.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware

import login
import role_management
import import_export
import dashboard
from student_stories import initialize_stories


@asynccontextmanager
async def lifespan(app):
    await run_in_threadpool(initialize_stories)
    yield


app = FastAPI(lifespan=lifespan)

# allows frontend to communicate with backend
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(login.router)
app.include_router(role_management.router)
app.include_router(import_export.router)
app.include_router(dashboard.router)


@app.get("/health")
def health_check():
    return {"status": "ok"}
