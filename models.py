"""Module 04: Structured Data Models using Python Dataclasses and Pydantic."""
from dataclasses import dataclass, field, asdict
from datetime import datetime
from typing import List, Literal, Optional
from pydantic import BaseModel, Field

PriorityType = Literal["High", "Medium", "Low"]
StatusType = Literal["todo", "in_progress", "done"]
ProviderType = Literal["ollama", "groq"]


@dataclass
class TaskEntity:
    """Pure Python OOP Dataclass representing a Kanban sub-task linked to a Main Goal."""
    title: str
    description: str = ""
    goal_title: str = "General Task"
    priority: PriorityType = "Medium"
    status: StatusType = "todo"
    due_date: str = "2026-11-30"
    tags: List[str] = field(default_factory=list)
    id: Optional[int] = None
    created_at: str = field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M"))

    def to_dict(self) -> dict:
        return asdict(self)


class TaskCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=120, examples=["Build WebSocket Sync"])
    description: Optional[str] = Field(default="", examples=["Broadcast Kanban updates live"])
    goal_title: str = Field(default="General Task", max_length=160, examples=["User Authentication Module"])
    priority: PriorityType = Field(default="Medium")
    status: StatusType = Field(default="todo")
    due_date: Optional[str] = Field(default="2026-11-30")
    tags: List[str] = Field(default_factory=list, examples=[["backend", "realtime"]])


class TaskStatusUpdate(BaseModel):
    status: StatusType


class TaskResponse(TaskCreate):
    id: int
    created_at: str


class AIGeneratedTask(BaseModel):
    title: str = Field(description="Actionable short sub-task title")
    description: str = Field(description="1-sentence implementation detail")
    priority: PriorityType = Field(description="High, Medium, or Low")
    due_date: str = Field(description="Target date in YYYY-MM-DD format")
    tags: List[str] = Field(default_factory=lambda: ["ai-planned"], description="1-2 short lowercase tags")


class AIPromptRequest(BaseModel):
    goal: str = Field(..., min_length=3, examples=["Build a FastAPI blog with JWT auth"])
    provider: ProviderType = Field(default="groq")
    model_name: Optional[str] = Field(default=None)


class GoalProgressSummary(BaseModel):
    goal_title: str
    total_subtasks: int
    completed_subtasks: int
    in_progress_subtasks: int
    todo_subtasks: int
    completion_rate: float


class AnalyticsSummary(BaseModel):
    total_tasks: int
    total_goals: int
    completion_rate: float
    by_status: dict[str, int]
    by_priority: dict[str, int]
    by_goal: List[GoalProgressSummary]
    unique_tags: List[str]
