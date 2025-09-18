from pydantic import BaseModel, EmailStr
from datetime import datetime
from typing import Optional, List
from .models import TaskStatus

class UserBase(BaseModel):
    username: str
    email: EmailStr

class UserCreate(UserBase):
    password: str

class UserLogin(BaseModel):
    username: str
    password: str

class UserResponse(UserBase):
    id: int
    created_at: datetime
    
    class Config:
        from_attributes = True

class Token(BaseModel):
    access_token: str
    token_type: str

class TokenData(BaseModel):
    username: Optional[str] = None

class TaskStatusLogResponse(BaseModel):
    id: int
    old_status: Optional[TaskStatus]
    new_status: TaskStatus
    changed_at: datetime
    changed_by: int
    
    class Config:
        from_attributes = True

class TaskBase(BaseModel):
    title: str
    description: Optional[str] = None
    due_date: Optional[datetime] = None
    responsible_by: int

class TaskCreate(TaskBase):
    pass

class TaskUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    due_date: Optional[datetime] = None
    responsible_by: Optional[int] = None

class TaskStatusUpdate(BaseModel):
    status: TaskStatus

class TaskResponse(TaskBase):
    id: int
    status: TaskStatus
    created_by: int
    created_at: datetime
    updated_at: datetime
    creator: UserResponse
    assignee: UserResponse
    status_logs: List[TaskStatusLogResponse]
    is_overdue: Optional[bool] = None
    completion_time: Optional[str] = None  # Time taken from in_progress to done
    
    class Config:
        from_attributes = True

class PaginationParams(BaseModel):
    page: int = 1
    limit: int = 10
    sort: Optional[str] = "created_at"
    order: Optional[str] = "desc"
    status: Optional[TaskStatus] = None

class PaginatedTaskResponse(BaseModel):
    tasks: List[TaskResponse]
    total: int
    page: int
    limit: int
    total_pages: int