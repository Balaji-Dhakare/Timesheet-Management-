from fastapi import FastAPI
from app.core import config
from fastapi.middleware.cors import CORSMiddleware
from app.database.databse import engine, Base
from app.routers import user

Base.metadata.create_all(bind=engine)

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
def greet():
    return "wecome to ums"


app.include_router(user.router)