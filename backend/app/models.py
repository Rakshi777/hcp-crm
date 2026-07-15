import uuid
from datetime import datetime
from sqlalchemy import Column, String, DateTime, Text, JSON, Enum
from .database import Base
import enum


def gen_id():
    return str(uuid.uuid4())


class SentimentEnum(str, enum.Enum):
    positive = "positive"
    neutral = "neutral"
    negative = "negative"


class HCP(Base):
    __tablename__ = "hcps"
    id = Column(String, primary_key=True, default=gen_id)
    name = Column(String, nullable=False)
    specialty = Column(String, nullable=True)
    hospital = Column(String, nullable=True)


class Interaction(Base):
    __tablename__ = "interactions"
    id = Column(String, primary_key=True, default=gen_id)
    hcp_id = Column(String, nullable=False)
    hcp_name = Column(String, nullable=False)
    interaction_type = Column(String, default="Meeting")
    interaction_time = Column(DateTime, default=datetime.utcnow)
    attendees = Column(JSON, default=list)
    topics_discussed = Column(Text, nullable=True)
    materials_shared = Column(JSON, default=list)
    samples_distributed = Column(JSON, default=list)
    sentiment = Column(Enum(SentimentEnum), default=SentimentEnum.neutral)
    outcomes = Column(Text, nullable=True)
    follow_up_actions = Column(JSON, default=list)
    raw_source_text = Column(Text, nullable=True)  # original chat/voice input
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
