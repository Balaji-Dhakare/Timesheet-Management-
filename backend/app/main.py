from fastapi import FastAPI
from .core import config

app = FastAPI()


@app.get("/")
def greet():
    return "wecome to ums"