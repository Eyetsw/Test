from sqlalchemy import Column, Integer, String, DateTime, Text, ForeignKey, Enum, Boolean
from sqlalchemy.sql import func
from datetime import datetime
import enum
from app.database import Base  

class User(Base):
    __tablename__ = "users"
    
    username = Column(String(50), primary_key=True, index=True)
    email = Column(String(100), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    created_at = Column(DateTime, default=datetime.now)


class TaskStatus(enum.Enum):
    pending = "pending"
    in_progress = "in_progress"
    done = "done"
    cancel = "cancel"

class StatusLog(Base):
    __tablename__ = "status_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(Integer, ForeignKey("tasks.id"), nullable=False)
    old_status = Column(String, nullable=True)  
    new_status = Column(String, nullable=False)  
    changed_at = Column(DateTime, default=datetime.now)  

class Task(Base):
    __tablename__ = "tasks"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, nullable=False)
    description = Column(String, nullable=True)
    due_date = Column(DateTime, nullable=False)
    created_by = Column(String, ForeignKey("users.username"), nullable=False)
    responsible_by = Column(String, ForeignKey("users.username"), nullable=False)
    status = Column(String, nullable=False, default="pending")
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    is_deleted = Column(Boolean, nullable=False, default=False)  