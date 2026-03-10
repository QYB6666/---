from datetime import datetime
from sqlalchemy import Column, Integer, String, Float, DateTime, Text, ForeignKey
from sqlalchemy.orm import relationship
from app.database import Base


class Document(Base):
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, index=True)
    filename = Column(String(255), nullable=False)
    original_name = Column(String(255), nullable=False)
    file_type = Column(String(20), nullable=False)
    file_size = Column(Integer, nullable=False)
    upload_time = Column(DateTime, default=datetime.utcnow)
    content_text = Column(Text, nullable=True)
    status = Column(String(50), default="uploaded")

    extracted_data = relationship("ExtractedData", back_populates="document", cascade="all, delete-orphan")


class ExtractedData(Base):
    __tablename__ = "extracted_data"

    id = Column(Integer, primary_key=True, index=True)
    document_id = Column(Integer, ForeignKey("documents.id"), nullable=False)
    field_name = Column(String(255), nullable=False)
    field_value = Column(Text, nullable=True)
    confidence = Column(Float, default=1.0)
    extract_time = Column(DateTime, default=datetime.utcnow)

    document = relationship("Document", back_populates="extracted_data")


class FillTask(Base):
    __tablename__ = "fill_tasks"

    id = Column(Integer, primary_key=True, index=True)
    template_name = Column(String(255), nullable=False)
    template_path = Column(String(500), nullable=True)
    output_path = Column(String(500), nullable=True)
    status = Column(String(50), default="pending")
    created_time = Column(DateTime, default=datetime.utcnow)
    completed_time = Column(DateTime, nullable=True)
    result_data = Column(Text, nullable=True)  # JSON string
