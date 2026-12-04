"""Offline tests for the Quarter 1 EDA helpers. Synthetic data only; skipped without pandas."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    import pandas as pd
    import eda
except ImportError:  # the collection workflow needs only the standard library
    pd = None


@unittest.skipIf(pd is None, 'pandas not installed; install quarter1/requirements_eda.txt')
class EdaTests(unittest.TestCase):
    def write(self, folder, name, rows):
        path = Path(folder) / name
        pd.DataFrame(rows).to_csv(path, index=False, encoding='utf-8-sig')
        return path

    def row(self, **overrides):
        base = {'record_id': 'c1:API-Claude-rpsd-safety-negative-01-1', 'tester': 'Collector1',
                'clinic_id': 'rpsd', 'topic': 'safety', 'question_framing': 'negative',
                'question_id': 'rpsd-safety-negative-01', 'provider': 'Claude', 'trial': '1',
                'status': 'success', 'response_text': 'Patients complained about delays.\nLine two "quoted".',
                'citation_urls': json.dumps(['https://www.fertilityclinicsandiego.com/a']),
                'search_count': '2'}
        base.update(overrides)
        return base

    def test_demo_covers_full_design(self):
        df = eda.add_features(eda.make_demo())
        self.assertEqual(len(df), 720)
        self.assertTrue((eda.coverage(df) == 24).all().all())

    def test_load_preserves_text_and_dedupes_identical_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.write(tmp, 'a.csv', [self.row()])
            self.write(tmp, 'b.csv', [self.row()])
            df = eda.load_responses(tmp)
        self.assertEqual(len(df), 1)
        self.assertEqual(df.response_text.iloc[0], 'Patients complained about delays.\nLine two "quoted".')

    def test_conflicting_duplicates_and_missing_columns_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.write(tmp, 'a.csv', [self.row()])
            self.write(tmp, 'b.csv', [self.row(response_text='Different text.')])
            with self.assertRaises(ValueError):
                eda.load_responses(tmp)
        with tempfile.TemporaryDirectory() as tmp:
            bad = self.row()
            bad.pop('provider')
            self.write(tmp, 'a.csv', [bad])
            with self.assertRaises(ValueError):
                eda.load_responses(tmp)

    def test_failed_rows_excluded(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.write(tmp, 'a.csv', [self.row(), self.row(record_id='x', status='failed')])
            self.assertEqual(len(eda.load_responses(tmp)), 1)

    def test_repeated_conflicting_versions_are_rejected(self):
        for changed in [self.row(response_text='Different text.'), self.row(search_count='9')]:
            with self.subTest(changed=changed), tempfile.TemporaryDirectory() as tmp:
                self.write(tmp, 'a.csv', [self.row(), self.row()])
                self.write(tmp, 'b.csv', [changed, changed])
                with self.assertRaisesRegex(ValueError, 'Conflicting rows share a record_id'):
                    eda.load_responses(tmp)

    def test_top_domains_without_usable_links_preserves_columns(self):
        for links in [[], ['https://vertexaisearch.cloud.google.com/x']]:
            for by in ['provider', 'clinic_id']:
                with self.subTest(links=links, by=by):
                    df = eda.add_features(pd.DataFrame([self.row(citation_urls=json.dumps(links))]))
                    domains = eda.top_domains(df, by=by)
                    self.assertTrue(domains.empty)
                    self.assertEqual(domains.columns.tolist(),
                                     [by, 'domain', 'responses_citing', 'share_%'])
                    # The notebook applies this filter even when no domains remain.
                    filtered = domains.loc[domains[by].astype(str) != 'Gemini']
                    self.assertTrue(filtered.empty)

    def test_features(self):
        df = eda.add_features(pd.DataFrame([
            self.row(),
            self.row(record_id='2', clinic_id='sdfc', citation_urls=json.dumps(['https://www.fertilityclinicsandiego.com/a']),
                     response_text='A class action settlement involved Reproductive Partners. I could not find more.'),
        ]))
        self.assertEqual(df.citations.tolist(), [1, 1])
        self.assertEqual(df.cites_own_site.tolist(), [True, False])
        self.assertEqual(df.mentions_other_clinic.tolist(), [False, True])
        self.assertEqual(df.theme_legal_privacy.tolist(), [False, True])
        self.assertEqual(df.says_limited_info.tolist(), [False, True])
        self.assertGreater(df.negative_terms_per_1k.iloc[0], 0)

    def test_opaque_domains_excluded_and_consistency(self):
        rows = [self.row(record_id=str(t), trial=str(t), provider='Gemini',
                         citation_urls=json.dumps(['https://vertexaisearch.cloud.google.com/x'])) for t in (1, 2, 3)]
        rows += [self.row(record_id=f'c{t}', trial=str(t)) for t in (1, 2, 3)]
        df = eda.add_features(pd.DataFrame(rows))
        domains = eda.top_domains(df)
        self.assertNotIn('vertexaisearch.cloud.google.com', set(domains.domain))
        consistency = eda.trial_consistency(df).set_index('provider').domain_overlap
        self.assertEqual(consistency['Claude'], 1.0)
        self.assertTrue(pd.isna(consistency['Gemini']))


if __name__ == '__main__':
    unittest.main()
