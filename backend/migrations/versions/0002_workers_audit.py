"""Worker lease and authentication audit."""
from alembic import op
from backend.app.core.database import WorkerLease, AuditEvent
revision='0002'
down_revision='0001'
branch_labels=None
depends_on=None
def upgrade():
    WorkerLease.__table__.create(op.get_bind(),checkfirst=True)
    AuditEvent.__table__.create(op.get_bind(),checkfirst=True)
def downgrade():
    AuditEvent.__table__.drop(op.get_bind())
    WorkerLease.__table__.drop(op.get_bind())
