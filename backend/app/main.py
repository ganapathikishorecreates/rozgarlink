from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.database import engine, Base
from app.api import auth, workers, hirers, jobs, payments, reviews, admin

app = FastAPI(
    title="RozgarLink API",
    description="Connecting daily wage workers with hirers across India",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

app.include_router(auth.router)
app.include_router(workers.router)
app.include_router(hirers.router)
app.include_router(jobs.router)
app.include_router(payments.router)
app.include_router(reviews.router)
app.include_router(admin.router)

@app.on_event("startup")
async def startup():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    print("RozgarLink backend is running!")
    print("Visit http://127.0.0.1:8000/docs to see all API routes!")

@app.get("/")
async def root():
    return {
        "message": "Welcome to RozgarLink API!",
        "version": "1.0.0",
        "docs": "http://127.0.0.1:8000/docs"
    }

@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "message": "RozgarLink backend is running perfectly!"
    }