"""Initial offline foundation schema."""
from alembic import op
from backend.app.core.database import Base
revision='0001'
down_revision=None
branch_labels=None
depends_on=None
TABLES=['users','sessions','organizations','memberships','records','agents','batches','metrics']
def upgrade(): Base.metadata.create_all(op.get_bind(),tables=[Base.metadata.tables[t] for t in TABLES])
def downgrade(): Base.metadata.drop_all(op.get_bind(),tables=[Base.metadata.tables[t] for t in TABLES])
