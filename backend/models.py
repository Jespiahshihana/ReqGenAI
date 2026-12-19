from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, Float, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship
from database import Base


class Document(Base):
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, index=True)
    filename = Column(String, nullable=False)
    file_type = Column(String)
    raw_text = Column(Text)
    status = Column(String, default="uploaded")   # uploaded -> analyzed
    overall_score = Column(Float, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    requirements = relationship("Requirement", back_populates="document",
                                cascade="all, delete-orphan")


class Requirement(Base):
    __tablename__ = "requirements"

    id = Column(Integer, primary_key=True, index=True)
    document_id = Column(Integer, ForeignKey("documents.id"))
    req_id = Column(String)                   # REQ-001
    text = Column(Text, nullable=False)
    req_type = Column(String, nullable=True)  # functional / non-functional
    score = Column(Float, nullable=True)
    level = Column(String, nullable=True)     # Good / Moderate / Poor
    improved_text = Column(Text, nullable=True)
    llm_scores = Column(JSON, nullable=True)
    document = relationship("Document", back_populates="requirements")
    issues = relationship("Issue", back_populates="requirement",
                          cascade="all, delete-orphan")


class Issue(Base):
    __tablename__ = "issues"

    id = Column(Integer, primary_key=True, index=True)
    requirement_id = Column(Integer, ForeignKey("requirements.id"))
    kind = Column(String)                     # ambiguity, vague_word, missing_shall ...
    severity = Column(String)                 # low / medium / high
    span = Column(String, nullable=True)      # the problem phrase
    explanation = Column(Text)

    requirement = relationship("Requirement", back_populates="issues")