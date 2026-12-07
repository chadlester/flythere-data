#!/usr/bin/env python3
"""Print the FAA 28-day cycle in effect today, for GitHub Actions ($GITHUB_OUTPUT).

    id=2612              d-TPP / AIRAC cycle (year, number in year)
    nasr=26_Nov_2026     date in the NASR subscription file names
    effective=2026-11-26
"""
import datetime

REFERENCE = datetime.date(2026, 11, 26)   # cycle 2612

today = datetime.datetime.now(datetime.timezone.utc).date()
start = REFERENCE + datetime.timedelta(days=28 * ((today - REFERENCE).days // 28))
number = (start.timetuple().tm_yday - 1) // 28 + 1
print(f"id={start.year % 100:02d}{number:02d}")
print(f"nasr={start.strftime('%d_%b_%Y')}")
print(f"effective={start.isoformat()}")
