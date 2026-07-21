import asyncio
import io
import uuid
from types import SimpleNamespace

from fastapi import UploadFile

from auth import CurrentUser
from routers import testcases


def test_background_generation_saves_set_in_requested_folder(monkeypatch):
    folder_id = uuid.uuid4()
    set_id = uuid.uuid4()
    db = SimpleNamespace(close=lambda: None)
    captured = {}

    monkeypatch.setattr(
        testcases,
        "generate_tc_csv",
        lambda feature_name, requirement_text, figma_url: SimpleNamespace(csv_text="generated csv"),
    )
    monkeypatch.setattr(
        testcases,
        "parse_tc_csv",
        lambda raw: SimpleNamespace(),
    )
    monkeypatch.setattr(testcases, "SessionLocal", lambda: db)

    def save_set(_db, **kwargs):
        captured.update(kwargs)
        return SimpleNamespace(id=set_id, test_case_count=3)

    monkeypatch.setattr(testcases, "_save_parsed_set", save_set)
    monkeypatch.setattr(testcases.tc_jobs, "finish_job", lambda *args, **kwargs: None)

    testcases._run_tc_generation(
        "job-1",
        "주문 관리",
        "요구사항",
        None,
        uuid.uuid4(),
        "tester@example.com",
        folder_id,
    )

    assert captured["folder_id"] == folder_id


def test_csv_upload_saves_set_in_current_folder(monkeypatch):
    folder_id = uuid.uuid4()
    db = SimpleNamespace(get=lambda model, item_id: SimpleNamespace() if item_id == folder_id else None)
    captured = {}

    monkeypatch.setattr(
        testcases,
        "parse_tc_csv",
        lambda raw: SimpleNamespace(),
    )

    def save_set(_db, **kwargs):
        captured.update(kwargs)
        return SimpleNamespace()

    monkeypatch.setattr(testcases, "_save_parsed_set", save_set)

    uploaded_file = UploadFile(filename="주문_관리_TC.csv", file=io.BytesIO(b"csv"))
    asyncio.run(
        testcases.upload_test_case_csv(
            file=uploaded_file,
            name=None,
            folder_id=folder_id,
            db=db,
            current_user=CurrentUser(id=uuid.uuid4(), email="tester@example.com"),
        )
    )

    assert captured["folder_id"] == folder_id
