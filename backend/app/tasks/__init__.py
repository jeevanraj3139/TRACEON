from app.tasks.diagnose_task import create_diagnose_task
from app.tasks.investigate_task import create_investigate_task
from app.tasks.observe_detect_task import create_observe_detect_task
from app.tasks.recommend_task import create_recommend_task

__all__ = [
    "create_diagnose_task",
    "create_investigate_task",
    "create_observe_detect_task",
    "create_recommend_task",
]
