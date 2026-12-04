"""CSV handoff checks with fixed model output; no model downloads or API calls."""
import contextlib
import importlib.util
import io
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import Mock, patch

import pandas as pd


SCRIPT = Path(__file__).resolve().parents[1] / 'sentiment.py'
spec = importlib.util.spec_from_file_location('sentiment_under_test', SCRIPT)
sentiment = importlib.util.module_from_spec(spec)
# Only the pipeline boundary is mocked; CSV handling and score calculation run normally.
stub = types.ModuleType('transformers')
stub.pipeline = Mock()
with patch.dict(sys.modules, {'transformers': stub}):
    spec.loader.exec_module(sentiment)

PREDICTIONS = [
    [{'label': 'negative', 'score': 0.7}, {'label': 'neutral', 'score': 0.2},
     {'label': 'positive', 'score': 0.1}],
    [{'label': 'negative', 'score': 0.1}, {'label': 'neutral', 'score': 0.3},
     {'label': 'positive', 'score': 0.6}],
]
GENERATED = ['prob_negative', 'prob_neutral', 'prob_positive', 'sentiment_label',
             'sentiment_score', 'sentiment_method', 'sentiment_version']


class SentimentTests(unittest.TestCase):
    def score_csv(self, frame):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / 'input.csv'
            output = Path(folder) / 'output.csv'
            frame.to_csv(source, index=False)
            original_bytes = source.read_bytes()
            classifier = Mock(return_value=PREDICTIONS)
            with patch.object(sentiment, 'pipeline', return_value=classifier) as factory:
                with patch.object(sys, 'argv', ['sentiment.py', '--input', str(source),
                                               '--output', str(output), '--text-col', 'response_text']):
                    with contextlib.redirect_stdout(io.StringIO()):
                        sentiment.main()
            self.assertEqual(source.read_bytes(), original_bytes)
            scored = pd.read_csv(output)
        factory.assert_called_once_with(
            'text-classification', model=sentiment.DEFAULT_MODEL, top_k=None,
            truncation=True, max_length=512, device=-1)
        classifier.assert_called_once_with(
            ['First answer.\nQuoted "text".', 'Second answer.'], batch_size=32)
        return scored

    def sample(self):
        return pd.DataFrame({
            'record_id': ['a', 'blank', 'b'],
            'question_framing': ['negative', 'neutral', 'neutral'],
            'response_text': ['First answer.\nQuoted "text".', float('nan'), 'Second answer.'],
        })

    def check_scores(self, scored):
        self.assertEqual(scored.record_id.tolist(), ['a', 'blank', 'b'])
        self.assertEqual(scored.loc[[0, 2], 'sentiment_label'].tolist(), ['negative', 'positive'])
        self.assertAlmostEqual(scored.loc[0, 'sentiment_score'], -0.6)
        self.assertAlmostEqual(scored.loc[2, 'sentiment_score'], 0.5)
        self.assertAlmostEqual(scored.loc[0, 'prob_negative'], 0.7)
        self.assertAlmostEqual(scored.loc[2, 'prob_positive'], 0.6)
        self.assertTrue(scored.loc[1, GENERATED].isna().all())
        self.assertEqual(scored.loc[0, 'sentiment_method'], 'RoBERTa')
        self.assertEqual(scored.loc[0, 'sentiment_version'], sentiment.DEFAULT_MODEL)
        pd.testing.assert_frame_equal(scored[self.sample().columns], self.sample())
        self.assertFalse(scored.columns.duplicated().any())

    def test_blank_track3_placeholders(self):
        frame = self.sample()
        for column in ['sentiment_score', 'sentiment_label', 'sentiment_method', 'sentiment_version']:
            frame[column] = ''
        self.check_scores(self.score_csv(frame))

    def test_existing_scores_are_replaced_including_blank_text_row(self):
        frame = self.sample()
        for column in GENERATED:
            frame[column] = 'old value'
        self.check_scores(self.score_csv(frame))

    def test_input_without_score_columns(self):
        self.check_scores(self.score_csv(self.sample()))


if __name__ == '__main__':
    unittest.main()
