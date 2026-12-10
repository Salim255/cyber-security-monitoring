"""All database tests use an isolated temporary database, never runtime storage."""

import os
import tempfile
import shutil
from pathlib import Path
import pytest

TEST_DATA = Path(tempfile.mkdtemp(prefix="sentinel-test-"))
os.environ["APP_DATA_DIR"] = str(TEST_DATA)
os.environ["EMAIL_TRANSPORT"] = "local_outbox"
os.environ["APP_MODE"] = "offline"
os.environ["APP_ENV_FILE"] = ""
os.environ["BOOTSTRAP_ADMIN_ENABLED"] = "false"
os.environ.pop("DATABASE_URL", None)


@pytest.fixture(scope="session", autouse=True)
def isolated_database():
    from backend.app.core.database import Base, engine

    Base.metadata.create_all(engine)
    yield
    engine.dispose()
    shutil.rmtree(TEST_DATA)
