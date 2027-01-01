import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import pytest

from app.routers import weather


@pytest.mark.asyncio
@pytest.mark.parametrize("minute", [0, 30])
async def test_rain_history_excludes_future_storm_and_counts_each_hour_once(minute):
    hour = datetime(2025, 1, 10, 12, tzinfo=timezone.utc)
    now = hour.replace(minute=minute)
    rows = [
        SimpleNamespace(hour=hour - timedelta(hours=i), avg_mm=1)
        for i in range(72, 0, -1)
    ]
    rows.append(SimpleNamespace(hour=hour, avg_mm=0))
    rows.append(SimpleNamespace(hour=hour + timedelta(hours=1), avg_mm=100))
    center, rain, latest = Mock(), Mock(), Mock()
    center.one_or_none.return_value = SimpleNamespace(lat=48.4, lon=2.6)
    rain.all.return_value = rows
    latest.scalar_one_or_none.return_value = None
    db = AsyncMock()
    db.execute.side_effect = [center, rain, latest, []]
    clusters = [{"name": "Fixture", "area_ids": [1]}]
    with patch.object(weather, "_load_clusters", return_value=clusters), \
         patch.object(weather, "datetime") as clock:
        clock.now.return_value = now
        response = await weather.get_conditions(db)

    cluster = json.loads(response.body)["clusters"][0]
    assert cluster["hourly_rain"] == [
        {"hour": row.hour.isoformat(), "mm": row.avg_mm} for row in rows[1:-1]
    ]
    for hours in (24, 48, 72):
        assert cluster[f"rain_{hours}h_mm"] == hours - 1
    assert cluster["hours_since_rain"] == 1 + minute / 60
