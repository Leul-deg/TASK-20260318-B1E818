from sqlalchemy.ext.asyncio import AsyncSession

from src.services.project_service import ProjectService


def test_project_diff_summary_added_removed_changed():
    service = ProjectService.__new__(ProjectService)
    old = {"a": 1, "b": 2}
    new = {"a": 3, "c": 9}
    summary = service._generate_diff_summary(old, new)
    assert "c: added" in summary
    assert "b: removed" in summary
    assert "a: changed" in summary


def test_project_diff_summary_no_changes():
    service = ProjectService.__new__(ProjectService)
    summary = service._generate_diff_summary({"x": 1}, {"x": 1})
    assert summary == "no changes"
