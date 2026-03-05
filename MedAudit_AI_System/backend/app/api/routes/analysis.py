from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.database.session import get_db
from app.models.bill import Bill
from app.models.analysis import AnalysisResult
from app.models.user import User
from app.api.routes.auth import get_current_user
from app.coordinator.agent_coordinator import run_pipeline

router = APIRouter()


async def _run_analysis(bill_id: str, user_id: str, file_path: str, db: AsyncSession):
    result_dict = run_pipeline(bill_id=bill_id, user_id=user_id, file_path=file_path)

    ar = AnalysisResult(
        bill_id=bill_id,
        user_id=user_id,
        final_risk_score=result_dict.get("final_risk_score", 0),
        fraud_probability=result_dict.get("fraud_probability", 0),
        statistical_anomaly_score=result_dict.get("statistical_anomaly_score", 0),
        baseline_deviation_score=result_dict.get("baseline_deviation_score", 0),
        risk_level=result_dict.get("risk_level", "unknown"),
        anomaly_count=result_dict.get("anomaly_count", 0),
        duplicate_count=result_dict.get("duplicate_count", 0),
        total_overcharge_inr=result_dict.get("total_overcharge_inr", 0),
        model_confidence=result_dict.get("model_confidence", 0),
        result_payload=result_dict,
        dispute_letter=result_dict.get("dispute_letter"),
        agent_messages=result_dict.get("agent_messages", []),
    )
    db.add(ar)

    # Update bill record
    bill_result = await db.execute(select(Bill).where(Bill.id == bill_id))
    bill = bill_result.scalar_one_or_none()
    if bill:
        bill.analyzed = True
        bill.status = "done"
        bill.hospital_name = result_dict.get("hospital_name")
        bill.total_inr = result_dict.get("total_inr", 0)

    await db.commit()


@router.post("/analyze/{bill_id}")
async def analyze_bill(
    bill_id: str,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(select(Bill).where(Bill.id == bill_id, Bill.user_id == current_user.id))
    bill = result.scalar_one_or_none()
    if not bill:
        raise HTTPException(status_code=404, detail="Bill not found")

    bill.status = "processing"
    await db.commit()

    background_tasks.add_task(_run_analysis, bill_id, current_user.id, bill.file_path, db)
    return {"message": "Analysis started", "bill_id": bill_id}


@router.get("/result/{bill_id}")
async def get_result(
    bill_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(select(AnalysisResult).where(AnalysisResult.bill_id == bill_id))
    ar = result.scalar_one_or_none()
    if not ar:
        raise HTTPException(status_code=404, detail="Analysis not found")
    return ar.result_payload


@router.get("/dispute-letter/{bill_id}")
async def dispute_letter(
    bill_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(select(AnalysisResult).where(AnalysisResult.bill_id == bill_id))
    ar = result.scalar_one_or_none()
    if not ar:
        raise HTTPException(status_code=404, detail="Analysis not found")
    return {"dispute_letter": ar.dispute_letter}


@router.post("/feedback/{bill_id}")
async def submit_feedback(
    bill_id: str,
    feedback: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(select(AnalysisResult).where(AnalysisResult.bill_id == bill_id))
    ar = result.scalar_one_or_none()
    if not ar:
        raise HTTPException(status_code=404, detail="Analysis not found")
    ar.feedback = feedback.get("outcome")
    await db.commit()
    return {"message": "Feedback recorded"}
