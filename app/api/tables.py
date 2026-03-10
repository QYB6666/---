import json
import logging
import os
import uuid
from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import FillTask
from app.services.table_fill import fill_template
from app.config import settings

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/tables", tags=["tables"])


@router.post("/fill")
def fill_table_endpoint(
    template: UploadFile = File(...),
    doc_ids: str = Form(...),          # JSON array string: "[1,2,3]"
    instructions: Optional[str] = Form(None),
    db: Session = Depends(get_db),
):
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)

    # Parse doc_ids
    try:
        document_ids: List[int] = json.loads(doc_ids)
    except (json.JSONDecodeError, ValueError):
        raise HTTPException(status_code=422, detail="doc_ids 格式不正确，应为 JSON 数组")

    # Save template file
    original_name = template.filename or "template"
    ext = original_name.rsplit(".", 1)[-1].lower() if "." in original_name else ""
    if ext not in ("docx", "xlsx"):
        raise HTTPException(status_code=422, detail="模板仅支持 .docx 或 .xlsx 格式")

    unique_name = f"tpl_{uuid.uuid4().hex}.{ext}"
    template_path = os.path.join(settings.UPLOAD_DIR, unique_name)
    content = template.file.read()
    with open(template_path, "wb") as f:
        f.write(content)

    # Create task record
    task = FillTask(
        template_name=original_name,
        template_path=template_path,
        status="processing",
        created_time=datetime.utcnow(),
    )
    db.add(task)
    db.commit()
    db.refresh(task)

    # Execute fill
    try:
        output_path = fill_template(
            db=db,
            task_id=task.id,
            template_path=template_path,
            document_ids=document_ids,
            user_instructions=instructions,
        )
        return {
            "task_id": task.id,
            "status": "completed",
            "output_file": os.path.basename(output_path),
            "message": "填写完成",
        }
    except Exception as e:
        task.status = "failed"
        task.result_data = json.dumps({"error": str(e)}, ensure_ascii=False)
        task.completed_time = datetime.utcnow()
        db.commit()
        logger.error("Fill task %d failed: %s", task.id, e)
        raise HTTPException(status_code=500, detail=f"填写失败: {e}")


@router.get("/tasks")
def list_tasks(db: Session = Depends(get_db)):
    tasks = db.query(FillTask).order_by(FillTask.created_time.desc()).all()
    return [
        {
            "id": t.id,
            "template_name": t.template_name,
            "status": t.status,
            "created_time": t.created_time.isoformat() if t.created_time else None,
            "completed_time": t.completed_time.isoformat() if t.completed_time else None,
            "has_output": bool(t.output_path and os.path.exists(t.output_path)),
        }
        for t in tasks
    ]


@router.get("/download/{task_id}")
def download_filled_template(task_id: int, db: Session = Depends(get_db)):
    task = db.query(FillTask).filter(FillTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    if task.status != "completed" or not task.output_path:
        raise HTTPException(status_code=404, detail="输出文件尚未生成")
    if not os.path.exists(task.output_path):
        raise HTTPException(status_code=404, detail="输出文件不存在")

    filename = os.path.basename(task.output_path)
    return FileResponse(
        path=task.output_path,
        filename=f"filled_{task.template_name}",
        media_type="application/octet-stream",
    )
