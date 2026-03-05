import uuid
from datetime import datetime
from sqlalchemy import String, DateTime, Float, Integer, ForeignKey, JSON
from sqlalchemy.orm import Mapped, mapped_column
from app.database.session import Base


class AnalysisResult(Base):
    __tablename__ = "analysis_results"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    bill_id: Mapped[str] = mapped_column(String, ForeignKey("bills.id"), unique=True, index=True)
    user_id: Mapped[str] = mapped_column(String, ForeignKey("users.id"))
    final_risk_score: Mapped[float] = mapped_column(Float, default=0.0)
    fraud_probability: Mapped[float] = mapped_column(Float, default=0.0)
    statistical_anomaly_score: Mapped[float] = mapped_column(Float, default=0.0)
    baseline_deviation_score: Mapped[float] = mapped_column(Float, default=0.0)
    risk_level: Mapped[str] = mapped_column(String, default="unknown")
    anomaly_count: Mapped[int] = mapped_column(Integer, default=0)
    duplicate_count: Mapped[int] = mapped_column(Integer, default=0)
    total_overcharge_inr: Mapped[float] = mapped_column(Float, default=0.0)
    model_confidence: Mapped[float] = mapped_column(Float, default=0.0)
    result_payload: Mapped[dict] = mapped_column(JSON, default=dict)
    dispute_letter: Mapped[str | None] = mapped_column(String, nullable=True)
    agent_messages: Mapped[list] = mapped_column(JSON, default=list)
    feedback: Mapped[str | None] = mapped_column(String, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
