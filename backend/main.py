from fastapi import FastAPI
from backend.routers import auth

app = FastAPI(title="Smart Health Companion", version="1.0.0")

# Include your auth router
app.include_router(auth.router, prefix="/auth", tags=["auth"])



@app.get("/")

async def read_root():
    return {"message": "welcome to the smart health companion"}