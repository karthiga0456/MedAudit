import os, shutil, uuid
from fastapi import APIRouter, Depends, UploadFile, File, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.database.session import get_db
from app.models.bill import Bill
from app.models.user import User
from app.api.routes.auth import get_current_user
from app.config.settings import settings

router = APIRouter()


@router.post("/upload")
async def upload_bill(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    ext = os.path.splitext(file.filename or "bill.pdf")[1]
    file_id = str(uuid.uuid4())
    file_path = os.path.join(settings.UPLOAD_DIR, f"{file_id}{ext}")

    with open(file_path, "wb") as f:
        shutil.copyfileobj(file.file, f)

    bill = Bill(
        user_id=current_user.id,
        file_path=file_path,
        original_filename=file.filename or "bill",
    )
    db.add(bill)
    await db.commit()
    await db.refresh(bill)
    return {"bill_id": bill.id, "filename": bill.original_filename, "status": bill.status}


@router.get("/")
async def list_bills(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(select(Bill).where(Bill.user_id == current_user.id).order_by(Bill.created_at.desc()))
    bills = result.scalars().all()
    return [
        {
            "id": b.id,
            "original_filename": b.original_filename,
            "hospital_name": b.hospital_name,
            "total_inr": b.total_inr,
            "status": b.status,
            "analyzed": b.analyzed,
            "created_at": b.created_at.isoformat(),
        }
        for b in bills
    ]


@router.get("/{bill_id}")
async def get_bill(
    bill_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(select(Bill).where(Bill.id == bill_id, Bill.user_id == current_user.id))
    bill = result.scalar_one_or_none()
    if not bill:
        raise HTTPException(status_code=404, detail="Bill not found")
    return {"id": bill.id, "hospital_name": bill.hospital_name, "total_inr": bill.total_inr, "status": bill.status}
