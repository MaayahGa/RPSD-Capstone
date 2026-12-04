from datetime import date
from pathlib import Path
import unittest
from unittest.mock import patch
from streamlit.testing.v1 import AppTest


class DashboardTests(unittest.TestCase):
    def setUp(self):
        fixture = Path(__file__).parent / "tests" / "fixtures" / "synthetic_reviews.csv"
        environment = patch.dict("os.environ", {"RPSD_TRACK4_CSV": str(fixture.resolve())})
        environment.start()
        self.addCleanup(environment.stop)

    def test_reviews_filters_views_and_missing_analysis(self):
        app = AppTest.from_file(str(Path(__file__).with_name('app.py')), default_timeout=30).run()
        def check():
            self.assertFalse(app.exception, [e.message for e in app.exception])
        check()
        self.assertEqual(app.radio(key='view').value, 'Cards')
        self.assertEqual(len([e for e in app.expander if e.label == 'Analysis details']), 6)
        app.selectbox(key='feed_page').set_value(2).run()
        check()
        app.radio(key='view').set_value('Table').run()
        check()
        self.assertEqual(len(app.dataframe[0].value), 12)
        app.selectbox(key='source_filter').set_value('Yelp').run()
        check()
        self.assertEqual(len(app.dataframe[0].value), 6)
        app.text_input(key='search').set_value('no-such-record-123456789').run()
        check()
        self.assertTrue(any('No matching reviews' in e.value for e in app.markdown))
        app.button(key='reset').click().run()
        check()
        self.assertEqual(len(app.dataframe[0].value), 12)
        app.selectbox(key='severity_filter').set_value('High').run()
        check()
        self.assertEqual(len(app.dataframe[0].value), 3)
        app.selectbox(key='severity_filter').set_value('Unclassified').run()
        app.selectbox(key='measure').set_value('Average sentiment score').run()
        check()
        self.assertEqual(len(app.dataframe[0].value), 1)
        self.assertTrue(app.dataframe[0].value.sentiment_label.eq('Unclassified').all())
        app.button(key='reset').click().run()
        app.selectbox(key='measure').set_value('Share of reviews').run()
        app.selectbox(key='reporting_dates_start_year').set_value(2026).run()
        app.selectbox(key='reporting_dates_start_month').set_value(1).run()
        app.selectbox(key='reporting_dates_start_day').set_value(1).run()
        # Draft edits do not filter records until Apply is clicked.
        self.assertEqual(len(app.dataframe[0].value), 12)
        app.button(key='reporting_dates_apply').click().run()
        check()
        self.assertEqual(len(app.dataframe[0].value), 9)
        app.radio(key='view').set_value('Cards').run()
        check()
        self.assertEqual(app.selectbox(key='feed_page').value, 1)

    def test_english_date_controls_validate_range_and_leap_days(self):
        app = AppTest.from_file(str(Path(__file__).with_name('app.py')), default_timeout=30).run()
        self.assertFalse(app.exception)
        self.assertEqual(len(app.date_input), 0)
        app.selectbox(key='reporting_dates_start_year').set_value(2024).run()
        app.selectbox(key='reporting_dates_start_month').set_value(2).run()
        self.assertIn('February', app.selectbox(key='reporting_dates_start_month').options)
        self.assertIn('29', app.selectbox(key='reporting_dates_start_day').options)
        app.selectbox(key='reporting_dates_start_day').set_value(29).run()
        app.selectbox(key='reporting_dates_start_year').set_value(2025).run()
        self.assertEqual(app.selectbox(key='reporting_dates_start_day').value, 28)
        app.selectbox(key='reporting_dates_end_year').set_value(2024).run()
        self.assertTrue(app.button(key='reporting_dates_apply').disabled)
        self.assertTrue(any('Start date must be' in e.value for e in app.error))
        app.button(key='reporting_dates_all').click().run()
        self.assertFalse(app.exception)
        self.assertFalse(app.button(key='reporting_dates_apply').disabled)
        self.assertEqual(app.selectbox(key='reporting_dates_start_year').value, 2024)


if __name__ == '__main__':
    unittest.main()
