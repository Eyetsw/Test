from sqlalchemy import Column, Integer, String, DateTime, Text, ForeignKey, Enum, Boolean
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
from datetime import datetime
import enum

Base = declarative_base()

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, index=True, nullable=False)
    email = Column(String(100), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    created_tasks = relationship("Task", foreign_keys="[Task.created_by]", back_populates="creator")
    assigned_tasks = relationship("Task", foreign_keys="[Task.responsible_by]", back_populates="assignee")

class TaskStatus(enum.Enum):
    pending = "pending"
    in_progress = "in_progress"
    done = "done"
    cancel = "cancel"

class Task(Base):
    __tablename__ = "tasks"
    
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(200), nullable=False)
    description = Column(Text)
    due_date = Column(DateTime)
    status = Column(Enum(TaskStatus), default=TaskStatus.pending, nullable=False)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    responsible_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    is_deleted = Column(Boolean, default=False, nullable=False)
    creator = relationship("User", foreign_keys=[created_by], back_populates="created_tasks")
    assignee = relationship("User", foreign_keys=[responsible_by], back_populates="assigned_tasks")
    status_logs = relationship("TaskStatusLog", back_populates="task", cascade="all, delete-orphan")

class TaskStatusLog(Base):
    __tablename__ = "task_status_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(Integer, ForeignKey("tasks.id"), nullable=False)
    old_status = Column(Enum(TaskStatus))
    new_status = Column(Enum(TaskStatus), nullable=False)
    changed_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    changed_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    task = relationship("Task", back_populates="status_logs")
    user = relationship("User")