"""Module 06 & 09: Calling Ollama & Groq LLM APIs and streaming validated sub-tasks."""
import json
from typing import Generator, List, Optional
import ollama
from groq import Groq
from config import GROQ_API_KEY, DEFAULT_OLLAMA_MODEL, DEFAULT_GROQ_MODEL
from models import AIGeneratedTask, TaskCreate, ProviderType
from storage import StorageManager


class PilotAIService:
    def __init__(self, api_key: str = GROQ_API_KEY):
        self.groq_client = Groq(api_key=api_key) if api_key else None

    def _raw_token_stream(
        self, goal: str, provider: ProviderType, model_name: Optional[str] = None
    ) -> Generator[str, None, None]:
        system_prompt = (
            "You are Project Pilot, a senior technical project manager. "
            "Break the user's Main Project Goal into 4 actionable software sub-tasks. "
            "Output strictly in NDJSON (one single-line JSON object per sub-task followed by newline). "
            "No markdown fences, no outer array brackets.\n"
            'Schema: {"title": "Short sub-task title", "description": "1-sentence detail", '
            '"priority": "High|Medium|Low", "due_date": "2026-11-25", "tags": ["tag1"]}'
        )

        if provider == "ollama":
            model = (model_name or "").strip() or DEFAULT_OLLAMA_MODEL
            if model == "llama3.2":
                model = "llama3.2:latest"
            stream = ollama.chat(
                model=model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"Main Project Goal: {goal}"},
                ],
                stream=True,
                options={"temperature": 0.2},
            )
            for chunk in stream:
                token = chunk.get("message", {}).get("content", "")
                if token:
                    yield token

        elif provider == "groq":
            if not self.groq_client:
                raise RuntimeError("GROQ_API_KEY environment variable is not set.")
            model = (model_name or "").strip() or DEFAULT_GROQ_MODEL

            # Auto-pick an enabled chat model on your Groq key if the requested one isn't available
            available = [
                m.id for m in self.groq_client.models.list().data
                if not any(x in m.id.lower() for x in ("whisper", "guard", "tts", "orpheus", "safeguard"))
            ]
            if available and model not in available:
                model = "openai/gpt-oss-20b" if "openai/gpt-oss-20b" in available else available[0]

            kwargs = {
                "model": model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"Main Project Goal: {goal}"},
                ],
                "stream": True,
                "temperature": 0.2,
            }
            if "gpt-oss" in model:
                kwargs["include_reasoning"] = False
                kwargs["reasoning_effort"] = "low"

            stream = self.groq_client.chat.completions.create(**kwargs)
            for chunk in stream:
                delta = chunk.choices[0].delta.content
                if delta:
                    yield delta

    def _extract_json_objects(self, buffer: str) -> tuple[List[str], str]:
        """Extracts complete {...} JSON blocks even when formatted across multiple lines."""
        objects: List[str] = []
        depth = 0
        start_idx = None
        last_consumed = 0
        in_string = False
        escape = False

        for i, ch in enumerate(buffer):
            if escape:
                escape = False
                continue
            if ch == "\\":
                escape = True
                continue
            if ch == '"':
                in_string = not in_string
                continue
            if in_string:
                continue

            if ch == "{":
                if depth == 0:
                    start_idx = i
                depth += 1
            elif ch == "}" and depth > 0:
                depth -= 1
                if depth == 0 and start_idx is not None:
                    objects.append(buffer[start_idx : i + 1])
                    last_consumed = i + 1
                    start_idx = None

        return objects, buffer[last_consumed:]

    def _save_raw_task(self, raw_json: str, goal: str, storage: StorageManager) -> Optional[dict]:
        try:
            data = json.loads(raw_json)
            if isinstance(data.get("priority"), str):
                data["priority"] = data["priority"].capitalize()
            if data.get("priority") not in ("High", "Medium", "Low"):
                data["priority"] = "Medium"
            ai_task = AIGeneratedTask.model_validate(data)
            return storage.create_task(
                TaskCreate(
                    title=ai_task.title,
                    description=ai_task.description,
                    goal_title=goal.strip() or "General Task",
                    priority=ai_task.priority,
                    status="todo",
                    due_date=ai_task.due_date,
                    tags=ai_task.tags,
                )
            )
        except Exception:
            return None

    def stream_validated_tasks(
        self, goal: str, provider: ProviderType, storage: StorageManager, model_name: Optional[str] = None
    ) -> Generator[str, None, None]:
        buffer = ""
        try:
            for token in self._raw_token_stream(goal, provider, model_name):
                buffer += token
                raw_objects, buffer = self._extract_json_objects(buffer)
                for raw_json in raw_objects:
                    saved = self._save_raw_task(raw_json, goal, storage)
                    if saved:
                        yield f"data: {json.dumps({'type': 'task', 'task': saved})}\n\n"

            yield f"data: {json.dumps({'type': 'done'})}\n\n"
        except Exception as exc:
            yield f"data: {json.dumps({'type': 'error', 'detail': str(exc)})}\n\n"
