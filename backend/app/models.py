from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


class WorkOrderStatus(str, Enum):
    PENDING = "待整改"
    IN_PROGRESS = "整改中"
    COMPLETED = "已整改"
    FAILED = "未整改"


class Inspection(Base):
    __tablename__ = "inspections"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    media_type: Mapped[str] = mapped_column(String(20), default="图片巡检", nullable=False)
    source_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    image_path: Mapped[str] = mapped_column(String(255), nullable=False)
    image_width: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    image_height: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    safety_score: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    score_level: Mapped[str] = mapped_column(String(20), default="安全", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    hazards: Mapped[list["Hazard"]] = relationship(
        "Hazard", back_populates="inspection", cascade="all, delete-orphan"
    )
    events: Mapped[list["InspectionEvent"]] = relationship(
        "InspectionEvent", back_populates="inspection", cascade="all, delete-orphan"
    )
    reports: Mapped[list["Report"]] = relationship(
        "Report", back_populates="inspection", cascade="all, delete-orphan"
    )


class Hazard(Base):
    __tablename__ = "hazards"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    inspection_id: Mapped[int] = mapped_column(ForeignKey("inspections.id"), nullable=False, index=True)
    hazard_type: Mapped[str] = mapped_column(String(50), nullable=False)
    risk_level: Mapped[str] = mapped_column(String(10), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    bbox: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    location: Mapped[str] = mapped_column(String(100), default="未知区域", nullable=False)
    vlm_confirmed: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    vlm_explanation: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    suggestion: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    inspection: Mapped["Inspection"] = relationship("Inspection", back_populates="hazards")
    work_orders: Mapped[list["WorkOrder"]] = relationship(
        "WorkOrder", back_populates="hazard", cascade="all, delete-orphan"
    )


class WorkOrder(Base):
    __tablename__ = "work_orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    hazard_id: Mapped[int] = mapped_column(ForeignKey("hazards.id"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default=WorkOrderStatus.PENDING.value, nullable=False)
    deadline: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    hazard: Mapped["Hazard"] = relationship("Hazard", back_populates="work_orders")
    reviews: Mapped[list["Review"]] = relationship(
        "Review", back_populates="work_order", cascade="all, delete-orphan"
    )


class Review(Base):
    __tablename__ = "reviews"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    work_order_id: Mapped[int] = mapped_column(ForeignKey("work_orders.id"), nullable=False, index=True)
    image_path: Mapped[str] = mapped_column(String(255), nullable=False)
    is_success: Mapped[bool] = mapped_column(Boolean, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    work_order: Mapped["WorkOrder"] = relationship("WorkOrder", back_populates="reviews")


class InspectionEvent(Base):
    __tablename__ = "inspection_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    inspection_id: Mapped[int] = mapped_column(ForeignKey("inspections.id"), nullable=False, index=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    risk_type: Mapped[str] = mapped_column(String(50), nullable=False)
    risk_level: Mapped[str] = mapped_column(String(10), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    image_path: Mapped[str] = mapped_column(String(255), nullable=False)
    bbox: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    location: Mapped[str] = mapped_column(String(100), default="未知区域", nullable=False)
    frame_time: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    source: Mapped[str] = mapped_column(String(20), default="图片巡检", nullable=False)

    inspection: Mapped["Inspection"] = relationship("Inspection", back_populates="events")


class Report(Base):
    __tablename__ = "reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    inspection_id: Mapped[int] = mapped_column(ForeignKey("inspections.id"), nullable=False, index=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    pdf_path: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    inspection: Mapped["Inspection"] = relationship("Inspection", back_populates="reports")
