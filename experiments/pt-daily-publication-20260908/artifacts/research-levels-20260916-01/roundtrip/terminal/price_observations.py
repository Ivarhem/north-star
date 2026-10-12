"""Observation ordering, without inventing provider timestamp precision."""
from .domain import instant


def observation_time(source, row):
    if source.get('provider') == 'kis_daily' and source.get('precision') == 'date':
        if row.get('at') is not None or source.get('provider_at') is not None:
            raise ValueError('date_precision_conflict')
        # A calendar completion boundary, explicitly NOT a provider timestamp.
        return instant(row['session_close_at'])
    return instant(row['at'])
