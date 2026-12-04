"""Use supplied analysis fields as-is; never infer sentiment from star ratings."""
from io import BytesIO
import pandas as pd

SENTIMENTS = ['Positive', 'Neutral', 'Negative', 'Unclassified']
SEVERITIES = ['None', 'Mild', 'Moderate', 'High', 'Unclassified']
TOPICS = {
    'topic_billing_finance': 'Billing & finance',
    'topic_clinical_coordinators': 'Clinical coordinators',
    'topic_clinical_physician_front_desk': 'Physician / front desk',
    'topic_lab_embryology': 'Lab / embryology',
    'topic_other': 'Other', 'topic_wholistic': 'Wholistic',
}
REQUIRED = {'review_id', 'review_date', 'source', 'rating', 'sentiment_label',
            'sentiment_score', 'severity_level', 'severity_score'}


def load_reviews(content):
    df = pd.read_csv(BytesIO(content), encoding='utf-8-sig', dtype={'review_id': str})
    missing = REQUIRED-set(df.columns)
    if missing:
        raise ValueError('Missing columns: '+', '.join(sorted(missing)))
    if df.empty:
        raise ValueError('The CSV has no review rows.')
    original = list(df.columns)
    for name in ['rating', 'sentiment_score', 'severity_score', 'confidence_score',
                 'owner_replied', 'has_text', 'duplicate_review_text']+list(TOPICS):
        if name in df:
            df[name] = pd.to_numeric(df[name], errors='coerce')
    df['_date'] = pd.to_datetime(df.review_date, format='mixed', errors='coerce').dt.normalize()
    invalid_dates = int(df['_date'].isna().sum())
    df = df[df['_date'].notna()].copy()
    if df.empty:
        raise ValueError('No valid review dates were found.')
    for source, target, allowed in [('sentiment_label', '_sentiment', SENTIMENTS),
                                     ('severity_level', '_severity', SEVERITIES)]:
        values = df[source].astype('string').str.strip().str.capitalize()
        df[target] = values.where(values.isin(allowed[:-1]), 'Unclassified').fillna('Unclassified')
    df['_source'] = df.source.fillna('Unknown').astype(str).str.strip().str.title()
    df['_reply'] = df.get('owner_replied', pd.Series(index=df.index, dtype=float)).map({1: 'Replied', 0: 'Not replied'}).fillna('Unknown')
    for name in TOPICS:
        if name not in df:
            df[name] = float('nan')
    return df, original, invalid_dates


def filter_reviews(df, start, end, sources, sentiments, severities, topic='All topics',
                   reply='All reply statuses', insurance='All periods', exclude_duplicates=False, query=''):
    mask = df['_date'].between(pd.Timestamp(start), pd.Timestamp(end))
    mask &= df['_source'].isin(sources) & df['_sentiment'].isin(sentiments) & df['_severity'].isin(severities)
    if topic != 'All topics':
        key = next(key for key, value in TOPICS.items() if value == topic)
        mask &= df[key].eq(1)
    if reply != 'All reply statuses':
        mask &= df['_reply'].eq(reply)
    if insurance != 'All periods' and 'insurance_period' in df:
        mask &= df.insurance_period.eq(insurance)
    if exclude_duplicates and 'duplicate_review_text' in df:
        mask &= ~df.duplicate_review_text.eq(1)
    if query:
        searchable = [c for c in ['review_id', 'subtopics', 'severity_basis', 'review_text', 'text'] if c in df]
        text = df[searchable].fillna('').astype(str).agg(' '.join, axis=1)
        mask &= text.str.contains(query, case=False, regex=False)
    return df.loc[mask].copy()


def metrics(df):
    n = len(df)
    classified = int(df['_sentiment'].ne('Unclassified').sum())
    positive = int(df['_sentiment'].eq('Positive').sum())
    return {'count': n, 'rating': df.rating.mean(), 'sentiment_score': df.sentiment_score.mean(),
            'severity_score': df.severity_score.mean(), 'classified': classified,
            'coverage': classified/n if n else None,
            'positive_share': positive/classified if classified else None,
            'high': int(df['_severity'].eq('High').sum()),
            'negative': int(df['_sentiment'].eq('Negative').sum())}


def trend(df, start, end, frequency='Monthly'):
    freq = {'Monthly': 'M', 'Quarterly': 'Q', 'Yearly': 'Y'}[frequency]
    periods = pd.period_range(pd.Timestamp(start).to_period(freq), pd.Timestamp(end).to_period(freq), freq=freq)
    if df.empty:
        counts = pd.DataFrame(0, index=periods, columns=SENTIMENTS)
    else:
        counts = pd.crosstab(df['_date'].dt.to_period(freq), df['_sentiment']).reindex(index=periods, columns=SENTIMENTS, fill_value=0).fillna(0).astype(int)
    counts.index.name = 'period'
    result = counts.reset_index().melt(id_vars='period', var_name='Sentiment', value_name='Reviews')
    result['Period'] = result['period'].dt.start_time
    total = result.groupby('period')['Reviews'].transform('sum')
    result['Share'] = result['Reviews'].div(total.where(total.ne(0)))
    means = df.groupby(df['_date'].dt.to_period(freq)).agg(Sentiment_score=('sentiment_score', 'mean'), Rating=('rating', 'mean'), Reviews=('review_id', 'size'))
    means = means.reindex(periods)
    means['Period'] = means.index.start_time
    return result, means.reset_index(drop=True)


def topic_summary(df):
    rows = []
    for key, label in TOPICS.items():
        matched = df[df[key].eq(1)]
        rows.append({'Topic': label, 'Mentions': len(matched),
                     'Negative': int(matched['_sentiment'].eq('Negative').sum()),
                     'High severity': int(matched['_severity'].eq('High').sum())})
    return pd.DataFrame(rows).sort_values('Mentions', ascending=False)


def export_csv(df, original):
    return df[[c for c in original if c in df]].to_csv(index=False).encode('utf-8-sig')
