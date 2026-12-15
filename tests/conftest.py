import pytest

from videoauto import config


@pytest.fixture(autouse=True)
def isolated_jobs(tmp_path, monkeypatch):
    """Mỗi test dùng thư mục jobs riêng, không đụng jobs/ thật."""
    monkeypatch.setenv("VIDEOAUTO_JOBS_DIR", str(tmp_path / "jobs"))
    monkeypatch.delenv("VA_AGENT", raising=False)
    config.settings.cache_clear()
    yield tmp_path / "jobs"
    config.settings.cache_clear()
