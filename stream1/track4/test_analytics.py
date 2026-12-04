from pathlib import Path
from io import BytesIO
import unittest
import pandas as pd
from analytics import load_reviews, filter_reviews, metrics, trend, topic_summary, export_csv, SENTIMENTS, SEVERITIES


class AnalyticsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.content = (Path(__file__).parent / 'tests' / 'fixtures' / 'synthetic_reviews.csv').read_bytes()
        cls.df, cls.columns, cls.bad = load_reviews(cls.content)

    def test_provided_data_totals(self):
        m = metrics(self.df)
        self.assertEqual(m['count'], 12)
        self.assertEqual(m['classified'], 11)
        self.assertEqual(m['high'], 3)
        self.assertEqual(m['negative'], 3)
        self.assertAlmostEqual(m['positive_share'], 6/11)
        self.assertEqual(self.bad, 0)

    def test_scores_not_inferred_or_replaced(self):
        source = pd.read_csv(BytesIO(self.content))
        pd.testing.assert_series_equal(source.sentiment_score, self.df.sentiment_score)
        pd.testing.assert_series_equal(source.severity_score, self.df.severity_score)
        self.assertEqual(self.df._sentiment.eq('Unclassified').sum(), 1)
        self.assertEqual(self.df._severity.eq('Unclassified').sum(), 1)
        self.assertTrue(self.df.loc[self.df._sentiment.eq('Unclassified'), 'sentiment_score'].isna().all())

    def test_filter_combination(self):
        chosen = filter_reviews(self.df, '2026-01-01', '2026-12-31', ['Google'], ['Negative'], ['High'])
        expected = self.df[(self.df._date.dt.year == 2026) & self.df.source.eq('google') & self.df.sentiment_label.eq('negative') & self.df.severity_level.eq('high')]
        self.assertEqual(chosen.review_id.tolist(), expected.review_id.tolist())
        self.assertTrue(filter_reviews(self.df, '2009-01-01', '2027-01-01', [], SENTIMENTS, SEVERITIES).empty)

    def test_trend_preserves_totals(self):
        for interval in ['Monthly', 'Quarterly', 'Yearly']:
            counts, means = trend(self.df, self.df._date.min(), self.df._date.max(), interval)
            self.assertEqual(counts.Reviews.sum(), len(self.df))
            self.assertEqual(counts.loc[counts.Sentiment.eq('Unclassified'), 'Reviews'].sum(), 1)
            shares = counts.groupby('period').Share.sum(min_count=1).dropna()
            self.assertTrue((shares-1).abs().lt(1e-12).all())
        counts, means = trend(self.df.iloc[:0], self.df._date.min(), self.df._date.max())
        self.assertEqual(counts.Reviews.sum(), 0)
        self.assertTrue(means.Sentiment_score.isna().all())

    def test_multi_label_topics(self):
        topics = topic_summary(self.df)
        self.assertGreater(topics.Mentions.sum(), len(self.df))
        self.assertEqual(topics.set_index('Topic').loc['Billing & finance', 'Mentions'], 4)

    def test_duplicate_exclusion_is_explicit(self):
        args = [self.df, self.df._date.min(), self.df._date.max(), ['Google', 'Yelp'], SENTIMENTS, SEVERITIES]
        self.assertEqual(len(filter_reviews(*args)), 12)
        self.assertEqual(len(filter_reviews(*args, exclude_duplicates=True)), 10)
        self.assertEqual(self.df._reply.eq('Unknown').sum(), 3)

    def test_export_original_schema(self):
        output = pd.read_csv(BytesIO(export_csv(self.df, self.columns)))
        self.assertEqual(output.columns.tolist(), self.columns)
        self.assertFalse(any(c.startswith('_') for c in output.columns))
        self.assertEqual(len(output), 12)

    def test_missing_schema_and_invalid_dates(self):
        with self.assertRaises(ValueError):
            load_reviews(b'review_id\n1\n')
        source = pd.read_csv(BytesIO(self.content))
        source.loc[0, 'review_date'] = 'invalid'
        df, _, bad = load_reviews(source.to_csv(index=False).encode())
        self.assertEqual(bad, 1)
        self.assertEqual(len(df), 11)


if __name__ == '__main__':
    unittest.main()
