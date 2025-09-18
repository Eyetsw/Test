from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, desc, asc
from datetime import datetime
from typing import Optional, List
import math

from ..database import get_db
from ..models import Task, User, TaskStatus, StatusLog
from ..schemas import (
    TaskCreate, TaskResponse, TaskUpdate, TaskStatusUpdate,
    PaginationParams, PaginatedTaskResponse
)
from ..auth import get_current_user

router = APIRouter(prefix="/tasks", tags=["tasks"])

def calculate_task_metrics(task: Task, status_logs: List[StatusLog]) -> tuple:
    is_overdue = False
    completion_time = None
    completion_status = None
    
    if task.due_date and task.status == TaskStatus.done.value:
        done_log = next((log for log in status_logs if log.new_status == TaskStatus.done.value), None)
        if done_log:
            is_overdue = done_log.changed_at > task.due_date
            completion_status = "over_time" if is_overdue else "in_time"
    elif task.due_date:
        is_overdue = datetime.now() > task.due_date

    if task.status == TaskStatus.done.value:
        in_progress_log = next((log for log in status_logs if log.new_status == TaskStatus.in_progress.value), None)
        done_log = next((log for log in status_logs if log.new_status == TaskStatus.done.value), None)
        if in_progress_log and done_log:
            completion_time = (done_log.changed_at - in_progress_log.changed_at).total_seconds()
    
    return is_overdue, completion_time, completion_status
    
@router.post("/", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
def create_task(
    task: TaskCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    responsible_user = db.query(User).filter(User.username == task.responsible_by).first()
    if not responsible_user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User '{task.responsible_by}' not found"
        )

    new_task = Task(
        title=task.title,
        description=task.description,
        due_date=task.due_date,
        created_by=current_user.username,  # ผู้สร้าง Task
        responsible_by=task.responsible_by,  # ผู้รับผิดชอบ Task
        status="pending",  
        created_at=datetime.now()
    )
    db.add(new_task)
    db.commit()
    db.refresh(new_task)

    initial_status_log = StatusLog(
        task_id=new_task.id,
        old_status=None,
        new_status="pending",
        changed_at=datetime.now()
    )
    db.add(initial_status_log)
    db.commit()

    status_logs = db.query(StatusLog).filter(
        StatusLog.task_id == new_task.id
    ).order_by(StatusLog.changed_at.asc()).all()

    is_overdue, completion_time, completion_status = calculate_task_metrics(new_task, status_logs)
    
    return {
        "id": new_task.id,
        "title": new_task.title,
        "description": new_task.description,
        "due_date": new_task.due_date,
        "created_by": new_task.created_by,
        "responsible_by": new_task.responsible_by,
        "status": new_task.status,
        "created_at": new_task.created_at,
        "status_logs": status_logs,
        "is_overdue": is_overdue,
        "completion_time": completion_time,
        "completion_status": completion_status
    }
    
@router.get("/", response_model=PaginatedTaskResponse)
def get_tasks(
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    sort: str = Query("created_at"),
    order: str = Query("desc"),
    status_filter: Optional[TaskStatus] = Query(None, alias="status"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    
    query = db.query(Task).filter(
        Task.responsible_by == current_user.username,
        Task.is_deleted == False
    )
    
    if status_filter:
        query = query.filter(Task.status == status_filter.value)
    
    sort_column = getattr(Task, sort, Task.created_at)
    if order.lower() == "asc":
        query = query.order_by(asc(sort_column))
    else:
        query = query.order_by(desc(sort_column))
    
    total = query.count()
    
    offset = (page - 1) * limit
    tasks = query.offset(offset).limit(limit).all()
    
    tasks_response = []
    for task in tasks:
        status_logs = db.query(StatusLog).filter(
            StatusLog.task_id == task.id
        ).order_by(StatusLog.changed_at.asc()).all()
        
        is_overdue, completion_time, completion_status = calculate_task_metrics(task, status_logs)
        
        task_dict = {
            "id": task.id,
            "title": task.title,
            "description": task.description,
            "due_date": task.due_date,
            "created_by": task.created_by,
            "responsible_by": task.responsible_by,
            "status": task.status,
            "created_at": task.created_at,
            "status_logs": status_logs,
            "is_overdue": is_overdue,
            "completion_time": completion_time,
            "completion_status": completion_status
        }
        tasks_response.append(task_dict)
    
    total_pages = math.ceil(total / limit)
    
    return PaginatedTaskResponse(
        tasks=tasks_response,
        total=total,
        page=page,
        limit=limit,
        total_pages=total_pages
    )

@router.put("/{task_id}", response_model=TaskResponse, description="แก้ไขรายละเอียด task - สามารถแก้ไข title, description, due_date, responsible_by")
def update_task(
    task_id: int,
    task_update: TaskUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    
    db_task = db.query(Task).filter(
        and_(
            Task.id == task_id,
            Task.is_deleted == False
        )
    ).first()
    
    if not db_task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )
    
    if db_task.created_by != current_user.username:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only task creator can edit the task"
        )
    
    if db_task.status != TaskStatus.pending.value:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Can only edit tasks that are in pending status"
        )
    
    update_data = task_update.dict(exclude_unset=True)
    
    if "responsible_by" in update_data:
        responsible_user = db.query(User).filter(User.username == update_data["responsible_by"]).first()
        if not responsible_user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Responsible user not found"
            )
    
    for field, value in update_data.items():
        setattr(db_task, field, value)
    
    db_task.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(db_task)
    
    status_logs = db.query(StatusLog).filter(
        StatusLog.task_id == task_id
    ).order_by(StatusLog.changed_at.asc()).all()

    is_overdue, completion_time, completion_status = calculate_task_metrics(db_task, status_logs)
    
    return {
        "id": db_task.id,
        "title": db_task.title,
        "description": db_task.description,
        "due_date": db_task.due_date,
        "created_by": db_task.created_by,
        "responsible_by": db_task.responsible_by,
        "status": db_task.status,
        "created_at": db_task.created_at,
        "status_logs": status_logs,
        "is_overdue": is_overdue,
        "completion_time": completion_time,
        "completion_status": completion_status
    }

@router.put("/update_status/{task_id}", response_model=TaskResponse, description="อัพเดตสถานะ task - ต้องส่งเฉพาะ status เท่านั้น")
def update_task_status(
    task_id: int,
    status_update: TaskStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    
    db_task = db.query(Task).filter(
        and_(
            Task.id == task_id,
            Task.is_deleted == False
        )
    ).first()
    
    if not db_task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )
    
    if db_task.responsible_by != current_user.username:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the responsible user can update task status"
        )
    
    current_status = db_task.status
    new_status = status_update.status
    
    current_status = TaskStatus(db_task.status)
    
    if current_status == TaskStatus.pending:
        if new_status not in [TaskStatus.in_progress, TaskStatus.cancel]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="From 'pending' status, you can only change to 'in_progress' or 'cancel'"
            )
    elif current_status == TaskStatus.in_progress:
        if new_status != TaskStatus.done:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="From 'in_progress' status, you can only change to 'done'"
            )
    elif current_status in [TaskStatus.done, TaskStatus.cancel]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot change status from '{current_status.value}'"
        )
        
    if new_status == TaskStatus.cancel and current_status != TaskStatus.pending:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Can only cancel tasks that are in 'pending' status"
        )
    
    old_status = db_task.status
    db_task.status = new_status.value
    db_task.updated_at = datetime.utcnow()
    
   
    status_log = StatusLog(
        task_id=task_id,
        old_status=old_status,
        new_status=new_status.value,
        changed_at=datetime.utcnow()
    )
    db.add(status_log)
    
    db.commit()
    db.refresh(db_task)
    
    status_logs = db.query(StatusLog).filter(
        StatusLog.task_id == task_id
    ).order_by(StatusLog.changed_at.asc()).all()

    is_overdue, completion_time, completion_status = calculate_task_metrics(db_task, status_logs)
    
    return {
        "id": db_task.id,
        "title": db_task.title,
        "description": db_task.description,
        "due_date": db_task.due_date,
        "created_by": db_task.created_by,
        "responsible_by": db_task.responsible_by,
        "status": db_task.status,
        "created_at": db_task.created_at,
        "status_logs": status_logs,
        "is_overdue": is_overdue,
        "completion_time": completion_time,
        "completion_status": completion_status
    }

@router.delete("/{task_id}")
def delete_task(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Get task
    db_task = db.query(Task).filter(
        and_(
            Task.id == task_id,
            Task.is_deleted == False
        )
    ).first()
    
    if not db_task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )
    
    if db_task.created_by != current_user.username:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only task creator can delete the task"
        )
    
    # Soft delete
    db_task.is_deleted = True
    db_task.updated_at = datetime.now()
    
    db.commit()
    
    return {"message": "Task deleted successfully"}