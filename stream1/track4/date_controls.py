"""English-only date controls, independent of the browser's calendar locale."""
from calendar import monthrange
from datetime import date

import streamlit as st

MONTHS = (
    'January', 'February', 'March', 'April', 'May', 'June',
    'July', 'August', 'September', 'October', 'November', 'December',
)


def draft_keys(key):
    return [f'{key}_{side}_{part}' for side in ('start', 'end') for part in ('year', 'month', 'day')]


def _select(label, options, initial, key, format_func=str):
    """Keep dependent month/day selections valid when the year changes."""
    initial = min(max(initial, options[0]), options[-1])
    if key in st.session_state and st.session_state[key] not in options:
        st.session_state[key] = min(max(st.session_state[key], options[0]), options[-1])
    return st.selectbox(label, options, key=key, format_func=format_func,
                        index=None if key in st.session_state else options.index(initial))


def _date_fields(side, initial, minimum, maximum, key):
    st.markdown(f'**{side.capitalize()} date**')
    year = _select('Year', list(range(minimum.year, maximum.year + 1)), initial.year, f'{key}_{side}_year')
    first_month = minimum.month if year == minimum.year else 1
    last_month = maximum.month if year == maximum.year else 12
    month = _select('Month', list(range(first_month, last_month + 1)), initial.month,
                    f'{key}_{side}_month', format_func=lambda m: MONTHS[m - 1])
    first_day = minimum.day if (year, month) == (minimum.year, minimum.month) else 1
    last_day = maximum.day if (year, month) == (maximum.year, maximum.month) else monthrange(year, month)[1]
    day = _select('Day', list(range(first_day, last_day + 1)), initial.day, f'{key}_{side}_day')
    return date(year, month, day)


def _apply(key, start, end):
    st.session_state[key] = (start, end)


def _all_dates(key, minimum, maximum):
    st.session_state[key] = (minimum, maximum)
    for draft_key in draft_keys(key):
        st.session_state.pop(draft_key, None)


def english_date_range(minimum, maximum, key='reporting_dates'):
    start, end = st.session_state.get(key, (minimum, maximum))
    st.markdown('<div class="date-range-label">Date range</div>', unsafe_allow_html=True)
    with st.container(key='english-date-range'):
        with st.popover(f'{start:%Y-%m-%d} — {end:%Y-%m-%d}', icon=':material/calendar_month:', width='stretch'):
            st.markdown('**Select date range**')
            left, right = st.columns(2)
            with left:
                draft_start = _date_fields('start', start, minimum, maximum, key)
            with right:
                draft_end = _date_fields('end', end, minimum, maximum, key)
            valid = draft_start <= draft_end
            if not valid:
                st.error('Start date must be on or before end date.')
            st.caption(f'Available dates: {minimum:%Y-%m-%d} to {maximum:%Y-%m-%d}')
            apply, reset = st.columns(2)
            apply.button('Apply date range', key=f'{key}_apply', type='primary', disabled=not valid,
                         on_click=_apply, args=(key, draft_start, draft_end), width='stretch')
            reset.button('All dates', key=f'{key}_all', on_click=_all_dates,
                         args=(key, minimum, maximum), width='stretch')
    return start, end
