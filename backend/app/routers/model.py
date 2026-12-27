import asyncio
import json
import logging
from threading import Event, Lock

import httpx
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.config import ROOT_DIR, settings
from app.database import get_db
from app.rag.vector_store import kb_instance
from app.routers.common import check_sensitive_words, sse
from app.services.llm_client import CONTEXT_WINDOW

router = APIRouter(prefix="/api/model", tags=["模型透视"], dependencies=[Depends(get_current_user)])
_inspection_lock = Lock()
logger = logging.getLogger(__name__)


class ForwardRequest(BaseModel):
    text: str = Field(min_length=1, max_length=160)


def _calculate(text, send, stopped):
    # Keep the CPU work, GGUF file and numerical library settings in one worker.
    if not _inspection_lock.acquire(blocking=False):
        send({"type": "error", "message": "已有逐层实验在运行，请稍后再试。"})
        return
    try:
        from app.services.forward_pass import forward
        for event in forward(text):
            if stopped.is_set():
                return
            send(event)
    except FileNotFoundError:
        send({"type": "error", "message": "缺少 v4 GGUF 或分词器文件，仍可查看内置示例。"})
    except ImportError:
        send({"type": "error", "message": "缺少计算依赖，请按 backend/requirements.txt 安装。"})
    except Exception:
        logger.exception("Local GGUF inspection failed")
        send({"type": "error", "message": "计算中断，请检查本地 v4 模型文件与运行环境。"})
    finally:
        _inspection_lock.release()


@router.post("/forward")
def inspect_forward(req: ForwardRequest, db: Session = Depends(get_db)):
    if not req.text.strip():
        raise HTTPException(status_code=400, detail="请输入一段短文本")
    check_sensitive_words(req.text, db)

    async def stream():
        loop = asyncio.get_running_loop()
        queue = asyncio.Queue()
        stopped = Event()

        def send(event):
            loop.call_soon_threadsafe(queue.put_nowait, sse(event))

        task = loop.run_in_executor(None, _calculate, req.text, send, stopped)
        task.add_done_callback(lambda _: queue.put_nowait(None))
        try:
            while (packet := await queue.get()) is not None:
                yield packet
        finally:
            stopped.set()

    return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-store"})


@router.get("/overview")
async def model_overview():
    """Read metadata without loading the model or returning prompts and templates."""
    model = settings.OLLAMA_MODEL
    try:
        async with httpx.AsyncClient(timeout=3, trust_env=False) as client:
            res = await client.post(f"{settings.OLLAMA_BASE_URL.rstrip('/')}/api/show", json={"model": model})
            res.raise_for_status()
            data = res.json()
            info = data.get("model_info") or {}
            family = info.get("general.architecture")
            metadata = {
                "family": family, "parameters": info.get("general.parameter_count"),
                "layers": info.get(f"{family}.block_count"),
                "hidden": info.get(f"{family}.embedding_length"),
                "quantization": (data.get("details") or {}).get("quantization_level"),
            }
    except (httpx.HTTPError, ValueError, AttributeError):
        metadata = None

    try:
        report = json.loads((ROOT_DIR / "result/eval_8models_report.json").read_text(encoding="utf-8"))
    except (ValueError, OSError):
        report = []
    return {
        "model": model, "metadata": metadata, "num_ctx": CONTEXT_WINDOW,
        "chunks": kb_instance.count(), "benchmarks": report if isinstance(report, list) else [],
    }
