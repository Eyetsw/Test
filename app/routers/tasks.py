from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, desc, asc
from datetime import datetime
from typing import Optional
import math

from ..database import get_db
from ..models import Task, User, TaskStatus, TaskStatusLog
from ..schemas import (
    TaskCreate, TaskResponse, TaskUpdate, TaskStatusUpdate,
    PaginationParams, PaginatedTaskResponse
)
from ..auth import get_current_user

router = APIRouter(prefix="/tasks", tags=["tasks"])

def create_status_log(db: Session, task_id: int, old_status: Optional[TaskStatus], new_status: TaskStatus, user_id: int):
    status_log = TaskStatusLog(
        task_id=task_id,
        old_status=old_status,
        new_status=new_status,
        changed_by=user_id
    )
    db.add(status_log)
    return status_log

def calculate_task_metrics(task: Task) -> tuple:
    is_overdue = None
    completion_time = None
    
    if task.due_date and task.status != TaskStatus.done:
        is_overdue = datetime.now() > task.due_date
    elif task.due_date and task.status == TaskStatus.done:
        done_log = next((log for log in task.status_logs if log.new_status == TaskStatus.done), None)
        if done_log:
            is_overdue = done_log.changed_at > task.due_date
    
    if task.status == TaskStatus.done:
        in_progress_log = next((log for log in task.status_logs if log.new_status == TaskStatus.in_progress), None)
        done_log = next((log for log in task.status_logs if log.new_status == TaskStatus.done), None)
        
        if in_progress_log and done_log:
            time_diff = done_log.changed_at - in_progress_log.changed_at
            days = time_diff.days
            hours, remainder = divmod(time_diff.seconds, 3600)
            minutes, _ = divmod(remainder, 60)
            completion_time = f"{days} days, {hours} hours, {minutes} minutes"
    
    return is_overdue, completion_time

@router.post("/", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
def create_task(
    task: TaskCreate, 
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    
    responsible_user = db.query(User).filter(User.id == task.responsible_by).first()
    if not responsible_user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Responsible user not found"
        )
    
    db_task = Task(
        title=task.title,
        description=task.description,
        due_date=task.due_date,
        responsible_by=task.responsible_by,
        created_by=current_user.id,
        status=TaskStatus.pending  
    )
    
    db.add(db_task)
    db.commit()
    db.refresh(db_task)
    
    create_status_log(db, db_task.id, None, TaskStatus.pending, current_user.id)
    db.commit()
    
    db.refresh(db_task)
    
    is_overdue, completion_time = calculate_task_metrics(db_task)
    db_task.is_overdue = is_overdue
    db_task.completion_time = completion_time
    
    return db_task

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
        and_(
            Task.responsible_by == current_user.id,
            Task.is_deleted == False
        )
    )
    
    if status_filter:
        query = query.filter(Task.status == status_filter)
    
    sort_column = getattr(Task, sort, Task.created_at)
    if order.lower() == "asc":
        query = query.order_by(asc(sort_column))
    else:
        query = query.order_by(desc(sort_column))
    
    total = query.count()
    
    offset = (page - 1) * limit
    tasks = query.offset(offset).limit(limit).all()
    
    for task in tasks:
        is_overdue, completion_time = calculate_task_metrics(task)
        task.is_overdue = is_overdue
        task.completion_time = completion_time
    
    total_pages = math.ceil(total / limit)
    
    return PaginatedTaskResponse(
        tasks=tasks,
        total=total,
        page=page,
        limit=limit,
        total_pages=total_pages
    )

@router.put("/{task_id}", response_model=TaskResponse)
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
    
    if db_task.created_by != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only task creator can edit the task"
        )
    
    if db_task.status != TaskStatus.pending:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Can only edit tasks that are in pending status"
        )
    
    update_data = task_update.dict(exclude_unset=True)
    
    if "responsible_by" in update_data:
        responsible_user = db.query(User).filter(User.id == update_data["responsible_by"]).first()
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
    
    is_overdue, completion_time = calculate_task_metrics(db_task)
    db_task.is_overdue = is_overdue
    db_task.completion_time = completion_time
    
    return db_task

@router.put("/update_status/{task_id}", response_model=TaskResponse)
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
    
    if db_task.responsible_by != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the responsible user can update task status"
        )
    
    current_status = db_task.status
    new_status = status_update.status
    
    valid_transitions = {
        TaskStatus.pending: [TaskStatus.in_progress, TaskStatus.cancel],
        TaskStatus.in_progress: [TaskStatus.done],
        TaskStatus.done: [],  # Cannot change from done
        TaskStatus.cancel: []  # Cannot change from cancel
    }
    
    if new_status not in valid_transitions[current_status]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid status transition from {current_status.value} to {new_status.value}"
        )
    
    # Update status
    old_status = db_task.status
    db_task.status = new_status
    db_task.updated_at = datetime.utcnow()
    
    # Create status log
    create_status_log(db, task_id, old_status, new_status, current_user.id)
    
    db.commit()
    db.refresh(db_task)
    
    # Calculate metrics
    is_overdue, completion_time = calculate_task_metrics(db_task)
    db_task.is_overdue = is_overdue
    db_task.completion_time = completion_time
    
    return db_task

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
    
    # Check if current user is the creator
    if db_task.created_by != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only task creator can delete the task"
        )
    
    # Soft delete
    db_task.is_deleted = True
    db_task.updated_at = datetime.utcnow()
    
    db.commit()
    
    return {"message": "Task deleted successfully"}