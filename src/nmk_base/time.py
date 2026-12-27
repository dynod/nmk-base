"""
Python module for time-related handling
"""

import sys
from datetime import datetime

from nmk.model.resolver import NmkStrConfigResolver


class TimeResolver(NmkStrConfigResolver):
    """
    Time information resolver
    """

    def get_value(self, name: str, with_date: bool, with_time: bool) -> str:  # type: ignore
        """
        Get time information (year, date or full date/time)

        :param with_date: Get the full date if true, only the year if false (and with_time is false)
        :param with_time: Get the time string if true (local time with time zone information)
        :return: Required time information
        """

        # Get current time
        now = datetime.now().astimezone()

        # Format output according to requirement
        date_format = "%Y-%m-%d"
        time_format = "%H:%M:%S" + ("%:z" if sys.version_info >= (3, 12) else "%z")
        if with_date and with_time:
            # Date and time
            format = f"{date_format} {time_format}"
        elif with_date:
            # Date only
            format = date_format
        elif with_time:
            # Time only
            format = time_format
        else:
            # Year only
            format = "%Y"
        return now.strftime(format)
