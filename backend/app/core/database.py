import os
from pathlib import Path
from sqlalchemy import (
    create_engine,
    event,
    Column,
    Integer,
    String,
    Float,
    ForeignKey,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import declarative_base, sessionmaker

ROOT = Path(__file__).resolve().parents[3]
data_setting = Path(os.environ.get("APP_DATA_DIR", "data"))
DATA = (data_setting if data_setting.is_absolute() else ROOT / data_setting).resolve()
DATA.mkdir(parents=True, exist_ok=True)
database_url = os.environ.get(
    "DATABASE_URL", "sqlite:///" + str(DATA / "cybersecurity.db")
)
if not database_url.startswith("sqlite:///"):
    raise ValueError("Only local SQLite databases are supported")
engine = create_engine(
    database_url,
    connect_args={"check_same_thread": False},
)


@event.listens_for(engine, "connect")
def configure(db, _):
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA busy_timeout=5000")


Base = declarative_base()
Session = sessionmaker(engine, expire_on_commit=False)


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    email = Column(String, unique=True, nullable=False)
    password = Column(String, nullable=False)
    name = Column(String)
    preferences = Column(Text, default="{}")


class LoginSession(Base):
    __tablename__ = "sessions"
    id = Column(String, primary_key=True)
    user_id = Column(ForeignKey("users.id"), nullable=False)
    expires = Column(Float, nullable=False)


class Organization(Base):
    __tablename__ = "organizations"
    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)


class Membership(Base):
    __tablename__ = "memberships"
    id = Column(Integer, primary_key=True)
    org_id = Column(ForeignKey("organizations.id"), nullable=False)
    user_id = Column(ForeignKey("users.id"), nullable=False)
    role = Column(String, nullable=False)
    __table_args__ = (UniqueConstraint("org_id", "user_id"),)


class Record(Base):
    __tablename__ = "records"
    id = Column(Integer, primary_key=True)
    org_id = Column(ForeignKey("organizations.id"), nullable=False, index=True)
    kind = Column(String, nullable=False, index=True)
    data = Column(Text, nullable=False)
    created = Column(Float, nullable=False, index=True)


class Agent(Base):
    __tablename__ = "agents"
    id = Column(Integer, primary_key=True)
    org_id = Column(ForeignKey("organizations.id"), nullable=False)
    asset_id = Column(ForeignKey("records.id"), nullable=False)
    secret = Column(String, nullable=False)
    heartbeat = Column(Float, default=0)
    revoked = Column(Integer, default=0)


class Batch(Base):
    __tablename__ = "batches"
    id = Column(Integer, primary_key=True)
    agent_id = Column(ForeignKey("agents.id"), nullable=False)
    batch_id = Column(String, nullable=False)
    created = Column(Float, nullable=False)
    __table_args__ = (UniqueConstraint("agent_id", "batch_id"),)


class Metric(Base):
    __tablename__ = "metrics"
    id = Column(Integer, primary_key=True)
    org_id = Column(ForeignKey("organizations.id"), nullable=False)
    asset_id = Column(ForeignKey("records.id"), nullable=False)
    timestamp = Column(Float, nullable=False, index=True)
    data = Column(Text, nullable=False)


class WorkerLease(Base):
    __tablename__ = "worker_leases"
    id = Column(String, primary_key=True)
    owner = Column(String, nullable=False)
    expires = Column(Float, nullable=False)


class AuditEvent(Base):
    __tablename__ = "authentication_events"
    id = Column(Integer, primary_key=True)
    user_id = Column(ForeignKey("users.id"))
    event = Column(String, nullable=False)
    created = Column(Float, nullable=False)
