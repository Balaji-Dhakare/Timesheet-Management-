from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select

from app.database.databse import Base, SessionLocal, engine
from app.models.user import Role
from app.routers import auth, user


def initialize_database() -> None:
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        existing_roles = set(db.scalars(select(Role.name)).all())
        missing_roles = {"admin", "user"} - existing_roles
        if missing_roles:
            db.add_all(Role(name=name) for name in sorted(missing_roles))
            db.commit()


initialize_database()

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
app.include_router(auth.router)