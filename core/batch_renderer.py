"""Fila de renderização: um vídeo por vez, em segundo plano."""
import itertools
import threading

from core import project_manager as pj
from core import template_manager as tm
from core import video_renderer as vr

_jobs: list[dict] = []
_lock = threading.Lock()
_ids = itertools.count(1)
_worker: threading.Thread | None = None

WAITING, RUNNING, DONE, FAILED = "na fila", "gerando", "pronto", "erro"


def add(project_ids: list[int], options: dict) -> int:
    """Coloca os projetos na fila e inicia o processamento. Ignora os já pendentes."""
    added = 0
    with _lock:
        pending = {j["project_id"] for j in _jobs if j["status"] in (WAITING, RUNNING)}
        for project_id in project_ids:
            project = pj.get_project(project_id)
            if project and project_id not in pending:
                _jobs.append({"id": next(_ids), "project_id": project_id, "title": project["title"],
                              "status": WAITING, "progress": 0.0, "error": "", "options": dict(options)})
                pending.add(project_id)
                added += 1
    _start()
    return added


def jobs() -> list[dict]:
    with _lock:
        return [dict(j) for j in _jobs]


def retry(job_id: int) -> None:
    with _lock:
        for job in _jobs:
            if job["id"] == job_id and job["status"] == FAILED:
                job.update(status=WAITING, progress=0.0, error="")
    _start()


def cancel_waiting() -> None:
    with _lock:
        _jobs[:] = [j for j in _jobs if j["status"] != WAITING]


def clear_finished() -> None:
    with _lock:
        _jobs[:] = [j for j in _jobs if j["status"] in (WAITING, RUNNING)]


def wait(timeout: float = 120) -> None:
    if _worker:
        _worker.join(timeout)


def _start() -> None:
    global _worker
    with _lock:
        if _worker is None and any(j["status"] == WAITING for j in _jobs):
            _worker = threading.Thread(target=_run, daemon=True)
            _worker.start()


def _run() -> None:
    global _worker
    while True:
        with _lock:
            job = next((j for j in _jobs if j["status"] == WAITING), None)
            if job is None:
                _worker = None
                return
            job["status"] = RUNNING
        try:
            if not pj.get_project(job["project_id"]):
                raise ValueError("O projeto foi excluído.")
            vr.render_project(job["project_id"], on_progress=lambda v: job.update(progress=v),
                              **tm.render_kwargs(job["options"]))
            job.update(status=DONE, progress=1.0)
        except Exception as error:  # um erro não pode parar a fila
            job.update(status=FAILED, error=str(error))
