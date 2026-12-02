"""Module 02 & 03: Pythonic Analytics Engine (Comprehensions, Sets, Counters, Goal Rollups)."""
from collections import Counter, defaultdict
from typing import List
from models import AnalyticsSummary, GoalProgressSummary


def compute_board_analytics(tasks: List[dict]) -> AnalyticsSummary:
    """Computes overall metrics, priority breakdown, unique tags, and per-Main-Goal sub-task rollups."""
    total = len(tasks)
    status_counts = Counter(t.get("status", "todo") for t in tasks)
    priority_counts = Counter(t.get("priority", "Medium") for t in tasks)

    by_status = {
        "todo": status_counts.get("todo", 0),
        "in_progress": status_counts.get("in_progress", 0),
        "done": status_counts.get("done", 0),
    }
    by_priority = {
        "High": priority_counts.get("High", 0),
        "Medium": priority_counts.get("Medium", 0),
        "Low": priority_counts.get("Low", 0),
    }

    completion_rate = round((by_status["done"] / total) * 100, 1) if total > 0 else 0.0

    # Set comprehension for O(1) deduplication of active tags across all sub-tasks
    unique_tags = sorted({tag.strip().lower() for t in tasks for tag in t.get("tags", []) if tag.strip()})

    # Group sub-tasks under their parent Main Goal (goal_title)
    grouped: dict[str, List[dict]] = defaultdict(list)
    for t in tasks:
        g_title = (t.get("goal_title") or "").strip() or "General Task"
        grouped[g_title].append(t)

    by_goal: List[GoalProgressSummary] = []
    for g_title, subtasks in grouped.items():
        g_total = len(subtasks)
        g_done = sum(1 for s in subtasks if s.get("status") == "done")
        g_prog = sum(1 for s in subtasks if s.get("status") == "in_progress")
        g_todo = sum(1 for s in subtasks if s.get("status") == "todo")
        g_rate = round((g_done / g_total) * 100, 1) if g_total > 0 else 0.0
        by_goal.append(
            GoalProgressSummary(
                goal_title=g_title,
                total_subtasks=g_total,
                completed_subtasks=g_done,
                in_progress_subtasks=g_prog,
                todo_subtasks=g_todo,
                completion_rate=g_rate,
            )
        )

    return AnalyticsSummary(
        total_tasks=total,
        total_goals=len(by_goal),
        completion_rate=completion_rate,
        by_status=by_status,
        by_priority=by_priority,
        by_goal=by_goal,
        unique_tags=unique_tags,
    )
