from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
import sqlalchemy
from sqlalchemy import inspect
from sqlalchemy.orm import Session
from contextlib import asynccontextmanager

from app.database import engine, get_db
from app.models import Base, User, Task
from app.routers import users, tasks

@asynccontextmanager
async def lifespan(app: FastAPI):
    print("Creating database tables...")
    Base.metadata.create_all(bind=engine)
    yield
    print("Application shutdown...")

app = FastAPI(
    lifespan=lifespan,
    title="User Management and Task Management API",
    description="A FastAPI application for user registration, authentication, and task management with status tracking",
    version="2.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(users.router)
app.include_router(tasks.router)

@app.get("/")
def read_root():
    return {
        "message": "Welcome to User Management and Task Management API",
        "docs": "/docs",
        "redoc": "/redoc"
    }

@app.get("/health")
def health_check():
    return {"status": "healthy"}


@app.get("/view-data")
async def view_data(db: Session = Depends(get_db)):
    try:
        users = db.query(User).all()
        users_data = [{
            "username": user.username,
            "email": user.email,
            "created_at": user.created_at
        } for user in users]

        tasks = db.query(Task).all()
        tasks_data = [{
            "id": task.id,
            "title": task.title,
            "description": task.description,
            "created_by": task.created_by,
            "responsible_by": task.responsible_by,
            "status": task.status,  
            "created_at": task.created_at,
            "is_deleted": task.is_deleted
        } for task in tasks]

        return {
            "users": users_data,
            "total_users": len(users_data),
            "tasks": tasks_data,
            "total_tasks": len(tasks_data)
        }
    except Exception as e:
        return {
            "error": str(e),
            "message": "เกิดข้อผิดพลาดในการดึงข้อมูล"
        }