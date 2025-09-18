# User Management and Task Management API

A comprehensive FastAPI application for user registration, authentication, and advanced task management with status tracking, pagination, and analytics.

## Features

### User Management
- User registration with password hashing
- JWT authentication
- Secure password storage

### Task Management
- Create, read, update, and delete tasks
- Status tracking with history logs
- Pagination and filtering
- Time tracking and overdue detection
- Soft delete functionality
- Role-based permissions

## Installation

1. Install dependencies:
```bash
pip install -r requirements.txt
```

2. Copy environment file and configure:
```bash
copy .env.example .env
```
Edit `.env` file and set your SECRET_KEY

3. Run the application:
```bash
uvicorn main:app --reload
```

The API will be available at http://localhost:8000

## API Documentation
Visit http://localhost:8000/docs for interactive API documentation.

## API Endpoints

### User Management
- `POST /users/register` - Register new user
- `POST /users/login` - Login and get JWT token

### Task Management
- `POST /tasks` - Create new task
- `GET /tasks` - Get paginated tasks with filtering
- `PUT /tasks/{id}` - Update task details (creator only, pending tasks only)
- `PUT /tasks/update_status/{id}` - Update task status (assignee only)
- `DELETE /tasks/{id}` - Soft delete task (creator only)

## Task Features

### Status Management
Tasks have four possible statuses:
- `pending` → `in_progress` → `done`
- `pending` → `cancel` (only from pending)

### Pagination & Filtering
- Page-based pagination
- Sort by any field (ascending/descending)
- Filter by status
- User sees only tasks they are responsible for

### Analytics
- Overdue detection (comparing due_date with completion time)
- Completion time calculation (time from in_progress to done)
- Status change history with timestamps

### Permissions
- **Task Creation**: Any authenticated user
- **Task Editing**: Only task creator, only pending tasks
- **Status Updates**: Only assignee (responsible_by user)
- **Task Deletion**: Only task creator (soft delete)