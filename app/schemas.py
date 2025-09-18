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
    username: str  
    created_at: datetime
    
    class Config:
        from_attributes = True

class Token(BaseModel):
    access_token: str
    token_type: str

class TokenData(BaseModel):
    username: Optional[str] = None

class StatusLogResponse(BaseModel):
    old_status: Optional[str]
    new_status: str
    changed_at: datetime
    
    class Config:
        from_attributes = True

class TaskBase(BaseModel):
    title: str
    description: Optional[str] = None
    due_date: Optional[datetime] = None
    responsible_by: str  

class TaskCreate(BaseModel):
    title: str
    description: Optional[str] = None
    due_date: datetime
    responsible_by: str

class TaskResponse(BaseModel):
    id: int
    title: str
    description: Optional[str]
    due_date: datetime
    created_by: str
    responsible_by: str
    status: str
    created_at: datetime
    status_logs: List[StatusLogResponse]
    is_overdue: bool = False
    completion_time: Optional[float] = None  
    completion_status: Optional[str] = None  
    class Config:
        from_attributes = True
        
class TaskUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    due_date: Optional[datetime] = None
    responsible_by: Optional[str] = None  # เปลี่ยนจาก int เป็น str

class TaskStatusUpdate(BaseModel):
    status: TaskStatus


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