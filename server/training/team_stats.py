"""A team's training week by week, for the coach tools in the browser (web-coach-tools.md). Pure functions over plain rows,
like stats.py and ranking.py."""

from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from targets.catalogue import get_face

from .stats import week_start


def first_week(now: datetime, tz: ZoneInfo, weeks: int) -> date:
    """The Monday the period starts on: `weeks` weeks up to and including the current one."""
    return week_start(now.astimezone(tz).date()) - timedelta(weeks=weeks - 1)


def _average(points: list[int]) -> float | None:
    return round(sum(points) / len(points), 3) if points else None


def compute_team_stats(members, last, shots, volume, now: datetime, tz: ZoneInfo, weeks: int, face: str | None, distance: Decimal | None, averages: bool) -> dict:
    """
    members: (user_id, name, managed) for everyone who is listed
    last:    user_id -> (session_id, started_at, session_type) of their latest session, any time
    shots:   (owner_id, started_at, face, distance_m, value, is_miss) for every arrow shot at a face
    volume:  (owner_id, started_at, arrow_count) for every volume entry
    Arrows are dated by the day their session started, in the viewer's time zone; rows outside the period are ignored.
    Every arrow counts for the arrows; the averages (only with `averages`, the team's ranking switch) count scored arrows on
    one face and distance, a miss as 0. Without face and distance the one the team shot most in the period is used.
    """
    start = first_week(now, tz, weeks)
    columns = [start + timedelta(weeks=i) for i in range(weeks)]
    index = {monday: i for i, monday in enumerate(columns)}
    week_of = lambda moment: index.get(week_start(moment.astimezone(tz).date()))

    arrows = defaultdict(lambda: [0] * weeks)
    scored = defaultdict(list)  # (face, distance) -> [(owner, week, points)]
    for owner, started_at, slug, distance_m, value, is_miss in shots:
        week = week_of(started_at)
        if week is None:
            continue
        arrows[owner][week] += 1
        spec = get_face(slug)
        if spec is None or not spec["rings"] or (value is None and not is_miss):
            continue
        scored[(slug, Decimal(distance_m).quantize(Decimal("0.1")))].append((owner, week, 0 if is_miss else value))
    for owner, started_at, count in volume:
        week = week_of(started_at)
        if week is not None:
            arrows[owner][week] += count

    choices = []
    if averages:
        choices = [
            {"face": slug, "face_name": get_face(slug)["name"], "distance_m": str(distance_m), "arrows": len(rows)}
            for (slug, distance_m), rows in scored.items()
        ]
        choices.sort(key=lambda c: (-c["arrows"], c["face"], c["distance_m"]))
        if face is None and choices:
            face, distance = choices[0]["face"], Decimal(choices[0]["distance_m"])
    else:
        face = distance = None
    points = defaultdict(lambda: [[] for _ in range(weeks)])
    for owner, week, value in scored.get((face, distance), []) if averages else []:
        points[owner][week].append(value)

    rows = []
    for user_id, name, managed in members:
        latest = last.get(user_id)
        row = {
            "user_id": user_id,
            "name": name,
            "managed": managed,
            "last_session": latest and {"id": latest[0], "started_at": latest[1], "type": latest[2]},
            "arrows": sum(arrows[user_id]),
            "weeks": list(arrows[user_id]),
            "scored_arrows": None,
            "average": None,
            "averages": None,
        }
        if averages:
            mine = points[user_id]
            row["scored_arrows"] = sum(len(p) for p in mine)
            row["average"] = _average([v for p in mine for v in p])
            row["averages"] = [_average(p) for p in mine]
        rows.append(row)
    rows.sort(key=lambda r: (r["name"].casefold(), r["user_id"]))
    return {
        "weeks": columns,
        "face": face,
        "distance_m": str(distance) if distance is not None else None,
        "max_value": get_face(face)["rings"][0]["value"] if face else None,
        "choices": choices,
        "rows": rows,
    }
