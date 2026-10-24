from fastapi import APIRouter, Query

router = APIRouter(prefix="/tasks", tags=["tasks"])


@router.get("/{task_id}")
def get_task_status(task_id: str):
    from app.workers.celery_app import celery_app

    result = celery_app.AsyncResult(task_id)

    return {
        "task_id": task_id,
        "status": result.status,
        "result": result.result if result.ready() else None,
        "traceback": result.traceback if result.failed() else None,
    }


@router.get("/{task_id}/wait")
def wait_for_task(
    task_id: str,
    timeout: int = Query(30, ge=1, le=300),
    interval: float = Query(0.5, ge=0.1, le=5.0),
):
    import time

    from app.workers.celery_app import celery_app

    result = celery_app.AsyncResult(task_id)
    start = time.time()

    while not result.ready() and time.time() - start < timeout:
        time.sleep(interval)

    return {
        "task_id": task_id,
        "status": result.status,
        "result": result.result if result.ready() else None,
        "traceback": result.traceback if result.failed() else None,
    }
