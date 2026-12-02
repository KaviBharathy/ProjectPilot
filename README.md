# Project Pilot — Goal -> Sub-Task Tree & Kanban Command Center

## Quick Start
1. Activate your virtual environment and install dependencies:
   ```powershell
   pip install -r requirements.txt
   ```
2. Start the FastAPI server (ignoring `.db` and `.json` changes):
   ```powershell
   uvicorn main:app --reload --reload-exclude "*.db" --reload-exclude "*.json"
   ```
3. Open `http://127.0.0.1:8000` in your browser:
   - **Goal -> Sub-Tasks Tree View** (Default): Automatically nests all AI-generated and manual sub-tasks under their parent **Main Project Goal**, with per-goal completion bars and `+ Add Sub-Task` buttons.
   - **Kanban Columns View**: Classic 3-column workflow (`To Do`, `In Progress`, `Done`) with parent goal badges on every card.
4. Run automated tests:
   ```powershell
   pytest -v
   ```
