from datetime import datetime, timezone, timedelta
import runpy

def test_stage04_start_date_matches_procurement_act_commencement():
    expected = datetime(2025, 2, 24, tzinfo=timezone.utc)
    for path in ("pipelines/azure_fts_schedule.py", "pipelines/azure_fts_schedule_v2.py"):
        worker = runpy.run_path(path)
        assert worker["HISTORY_START"] == expected

def test_cursor_does_not_skip_missing_windows():
    worker = runpy.run_path("pipelines/azure_fts_schedule_v2.py")
    start = worker["HISTORY_START"]
    day = timedelta(days=1)
    edges = {start: [start + day], start + 2*day: [start + 3*day]}
    assert worker["cursor"](start, start + 3*day, edges) == start + day
