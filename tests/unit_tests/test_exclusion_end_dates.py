"""Exclusions with no end date ("until further notice") must stay in force."""

import datetime

import pandas as pd

from messaging.mappers.mapper_util import NO_END_DATE, map_activity_exclusion_create, map_activity_exclusion_update
from pear_schedule.scheduler.individualScheduling import _get_max_enddate
from pear_schedule.scheduler.gapFill import is_excluded
from pear_schedule.scheduler.utils import checkActivityExcluded

WEEK_START = datetime.datetime(2026, 10, 12)
BASE = {"id": 1, "patient_id": 3, "centre_activity_id": 5, "start_date": "2026-10-01", "is_deleted": False}


class TestMapper:
    def test_null_end_date_means_no_end(self):
        """Used to become now(), so the exclusion ran out the day it arrived."""
        assert map_activity_exclusion_create({**BASE, "end_date": None})["EndDateTime"] == NO_END_DATE

    def test_missing_end_date_means_no_end(self):
        assert map_activity_exclusion_create(dict(BASE))["EndDateTime"] == NO_END_DATE

    def test_update_clearing_end_date_means_no_end(self):
        assert map_activity_exclusion_update({**BASE, "end_date": None})["EndDateTime"] == NO_END_DATE

    def test_real_end_date_is_kept(self):
        assert map_activity_exclusion_create({**BASE, "end_date": "2026-10-20"})["EndDateTime"] == datetime.datetime(2026, 10, 20)


class TestCheckActivityExcluded:
    def test_no_end_date_excludes_every_day(self):
        for end in (None, pd.NaT, NO_END_DATE):
            assert all(checkActivityExcluded(5, {5: end}, d, WEEK_START) for d in range(6)), end

    def test_past_end_date_no_longer_excludes(self):
        assert not checkActivityExcluded(5, {5: datetime.datetime(2026, 10, 1)}, 0, WEEK_START)


class TestMaxEndDate:
    def test_no_end_wins(self):
        later = pd.Timestamp("2026-11-01")
        assert _get_max_enddate(pd.NaT, later) is None
        assert _get_max_enddate(later, pd.NaT) is None
        assert _get_max_enddate(later, pd.Timestamp("2026-10-01")) == later


class TestEndDayIncluded:
    """The end date arrives as midnight, but Regenerate builds with week_start at the time
    it was pressed. The end day must still be excluded (an exclusion ending Saturday
    covers Saturday), whatever the time of day."""

    AFTERNOON = datetime.datetime(2026, 11, 30, 17, 16)  # Monday, as Regenerate at 5:16 pm sees it
    SAT = 5

    def test_end_day_excluded_when_regenerated_in_the_afternoon(self):
        end = datetime.datetime(2026, 12, 5)  # "5 Dec" from the web app
        assert checkActivityExcluded(5, {5: end}, self.SAT, self.AFTERNOON)
        assert is_excluded(5, {5: end}, self.SAT, self.AFTERNOON)

    def test_pandas_end_date_too(self):
        end = pd.Timestamp("2026-12-05")
        assert checkActivityExcluded(5, {5: end}, self.SAT, self.AFTERNOON)
        assert is_excluded(5, {5: end}, self.SAT, self.AFTERNOON)

    def test_day_after_end_not_excluded(self):
        end = datetime.datetime(2026, 12, 4)
        assert not checkActivityExcluded(5, {5: end}, self.SAT, self.AFTERNOON)
        assert not is_excluded(5, {5: end}, self.SAT, self.AFTERNOON)

    def test_no_end_date_value_still_works(self):
        """9999-12-31 is past what pandas can hold, so it must not be turned into a Timestamp."""
        assert checkActivityExcluded(5, {5: NO_END_DATE}, self.SAT, self.AFTERNOON)
        assert is_excluded(5, {5: NO_END_DATE}, self.SAT, self.AFTERNOON)
