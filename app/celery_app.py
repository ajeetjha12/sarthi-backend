from celery import Celery

from app.config import settings

celery = Celery("sarthi", broker=settings.redis_url, backend=settings.redis_url)


@celery.task(name="sarthi.background_task")
def background_task(prompt: str) -> str:
    """Long-running agent job (run without streaming)."""
    import asyncio

    from app.agent import run_agent

    async def _run() -> str:
        out = ""
        async for ev in run_agent(prompt, []):
            if ev["type"] == "token":
                out += ev["content"]
        return out

    return asyncio.run(_run())
