import sys
import os

# Ensure project root is in sys.path for test discovery and imports
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

import shutil

import pytest

# 測試執行時需要自 cwd 讀取的唯讀專案檔（複製到隔離目錄，避免測試改到真實檔案）
_READONLY_FIXTURE_PATHS = ("sources.yaml", "prompts")


@pytest.fixture(autouse=True)
def _isolate_cwd(tmp_path, monkeypatch):
    """Run every test in an isolated cwd.

    pipeline.py writes outputs with cwd-relative paths (latest_distilled.json,
    latest_newsletter.md, data/archive, data/signals). Without isolation a test
    that drives run_pipeline() truncates the tracked files in the repo root.
    """
    project_root = os.path.abspath(os.path.dirname(__file__))
    for rel in _READONLY_FIXTURE_PATHS:
        src = os.path.join(project_root, rel)
        dst = tmp_path / rel
        if os.path.isdir(src):
            shutil.copytree(src, dst)
        elif os.path.isfile(src):
            shutil.copy2(src, dst)
    monkeypatch.chdir(tmp_path)
    yield
