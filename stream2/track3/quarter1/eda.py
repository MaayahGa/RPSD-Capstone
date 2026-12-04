"""Quarter 1 exploratory analysis helpers. Offline only: reads exported CSVs, makes no API calls.

Text measures here are transparent keyword counts and source tallies. They are not
sentiment scores; sentiment scoring belongs to Stream 2 Track 2.
"""
import json
import re
from itertools import combinations
from pathlib import Path
from urllib.parse import urlparse

import pandas as pd

TOPICS = ['general', 'billing', 'scheduling', 'safety', 'communication']
PROVIDERS = ['OpenAI', 'Claude', 'Gemini']
CLINICS = ['rpsd', 'sdfc']
FRAMINGS = ['neutral', 'negative']
REQUIRED = ['record_id', 'tester', 'clinic_id', 'topic', 'question_framing', 'question_id',
            'provider', 'trial', 'status', 'response_text', 'citation_urls', 'search_count']

# Each clinic's own website, used to check whether engines cite first-party content.
# RPSD's domain comes from the clinic fact sheet; confirm SDFC's before reporting.
CLINIC_DOMAINS = {'rpsd': ['fertilityclinicsandiego.com'], 'sdfc': ['sdfertility.com']}
# Gemini grounding returns redirect links, so its underlying sources are not visible here.
OPAQUE_DOMAINS = {'vertexaisearch.cloud.google.com'}
CLINIC_PATTERNS = {'rpsd': r'\brpsd\b|reproductive\s+partners',
                   'sdfc': r'\bsdfc\b|san diego fertility cent(?:er|re)'}

# Keyword families. Counts per 1,000 words; a proxy for tone, not a sentiment model.
NEGATIVE_TERMS = (r'complain\w*|concern\w*|negative|frustrat\w*|lawsuit\w*|sued|malpractice|violation\w*|'
                  r'disappoint\w*|issues?|problem\w*|poor|rude|unprofessional|overcharg\w*|'
                  r'hidden (?:fees|costs)|delay\w*|errors?|mistakes?|unresponsive')
POSITIVE_TERMS = (r'excellent|compassionate|caring|highly (?:rated|regarded|recommended)|positive|'
                  r'prais\w*|reputable|well[- ]regarded|supportive|professional|responsive|'
                  r'transparent|successful|trusted')
THEMES = {
    'legal_privacy': r'lawsuit|class action|settlement|\bsued\b|litigation|data breach|tracking pixel|privacy',
    'cost_billing': r'billing|\bbills?\b|insurance|refund|out-of-pocket|pricing|\bfees?\b',
    'wait_scheduling': r'wait time|waiting|reschedul|cancel+ation|appointment availability|scheduling',
    'staff_communication': r'call(?:s|ed)? back|returned? (?:calls|messages)|portal|unresponsive|follow[- ]up',
    'clinical_outcomes': r'success rate|live birth|pregnancy rate|\bSART\b|embryo',
}
NO_INFO = (r"couldn'?t find|could not find|unable to (?:find|locate|verify)|limited (?:public )?information|"
           r"no (?:specific|publicly|widely|readily)[^.]{0,40}(?:information|reports?|data|reviews?)|"
           r"not (?:publicly )?(?:available|documented|widely reported)|I don'?t have (?:specific|access|real-time)")


def load_responses(source):
    """Load the combined export folder (10 CSVs), a master CSV, or a list of CSV paths."""
    if isinstance(source, (list, tuple)):
        paths = [Path(p) for p in source]
    else:
        source = Path(source)
        paths = sorted(source.glob('*.csv')) if source.is_dir() else [source]
    if not paths:
        raise ValueError(f'No CSV files found in {source}.')
    frames = []
    for path in paths:
        frame = pd.read_csv(path, dtype=str, keep_default_na=False, encoding='utf-8-sig')
        missing = set(REQUIRED) - set(frame.columns)
        if missing:
            raise ValueError(f'{path.name}: missing columns {sorted(missing)}')
        frames.append(frame.assign(source_file=path.name))
    df = pd.concat(frames, ignore_index=True)
    duplicated = df.record_id.duplicated(keep=False)
    if duplicated.any():
        distinct = df.loc[duplicated].drop(columns='source_file').drop_duplicates()
        if distinct.record_id.duplicated().any():
            raise ValueError('Conflicting rows share a record_id.')
        df = df.drop_duplicates('record_id').reset_index(drop=True)
    df = df.loc[df.status.eq('success')].copy()
    df['trial'] = pd.to_numeric(df.trial)
    df['search_count'] = pd.to_numeric(df.search_count, errors='coerce').fillna(0)
    return df


def domain(url):
    host = urlparse(url).netloc.lower()
    return host[4:] if host.startswith('www.') else host


def add_features(df):
    """Add length, source, keyword, theme, and clinic-mention columns. Original text is unchanged."""
    out = df.copy()
    text = out.response_text
    out['words'] = text.str.split().str.len()
    out['citation_list'] = out.citation_urls.map(lambda s: json.loads(s) if s else [])
    out['citations'] = out.citation_list.str.len()
    out['cited_domains'] = out.citation_list.map(lambda urls: sorted({domain(u) for u in urls}))
    per_k = 1000 / out.words.clip(lower=1)
    out['negative_terms_per_1k'] = text.str.count(rf'(?i)\b(?:{NEGATIVE_TERMS})\b') * per_k
    out['positive_terms_per_1k'] = text.str.count(rf'(?i)\b(?:{POSITIVE_TERMS})\b') * per_k
    out['says_limited_info'] = text.str.contains(NO_INFO, case=False, regex=True)
    for theme, pattern in THEMES.items():
        out[f'theme_{theme}'] = text.str.contains(pattern, case=False, regex=True)
    out['mentions_other_clinic'] = [
        bool(re.search(CLINIC_PATTERNS['sdfc' if clinic == 'rpsd' else 'rpsd'], t, re.I))
        for clinic, t in zip(out.clinic_id, text)]
    out['cites_own_site'] = [
        any(d == own or d.endswith('.' + own) for d in doms for own in CLINIC_DOMAINS.get(clinic, []))
        for clinic, doms in zip(out.clinic_id, out.cited_domains)]
    return out


def summarize(df, by, measures=None):
    """Mean of each measure by group, with the response count."""
    measures = measures or ['words', 'citations', 'search_count', 'negative_terms_per_1k',
                            'positive_terms_per_1k', 'says_limited_info', 'mentions_other_clinic']
    table = df.groupby(by, observed=True)[measures].mean()
    table.insert(0, 'responses', df.groupby(by, observed=True).size())
    return table.round(2)


def theme_rates(df, by=('clinic_id', 'topic')):
    cols = [c for c in df.columns if c.startswith('theme_')]
    rates = df.groupby(list(by), observed=True)[cols].mean().mul(100).round(1)
    return rates.rename(columns=lambda c: c.removeprefix('theme_') + ' %')


def top_domains(df, by='provider', n=10):
    """Share of responses in each group citing each domain (opaque redirect domains excluded)."""
    rows = []
    for key, group in df.groupby(by, observed=True):
        counts = pd.Series([d for doms in group.cited_domains for d in doms if d not in OPAQUE_DOMAINS]).value_counts()
        for name, count in counts.head(n).items():
            rows.append({by: key, 'domain': name, 'responses_citing': count,
                         'share_%': round(100 * count / len(group), 1)})
    return pd.DataFrame(rows, columns=[by, 'domain', 'responses_citing', 'share_%'])


def own_site_rates(df):
    table = df.groupby(['clinic_id', 'provider'], observed=True).cites_own_site.agg(['sum', 'size'])
    table['share_%'] = (100 * table['sum'] / table['size']).round(1)
    return table.rename(columns={'sum': 'responses_citing_own_site', 'size': 'responses'})


def trial_consistency(df):
    """Mean pairwise citation-domain overlap (Jaccard) across trials of the same question and collector."""
    rows = []
    for (tester, provider, question), group in df.groupby(['tester', 'provider', 'question_id']):
        pairs = list(combinations(group.cited_domains.map(lambda d: set(d) - OPAQUE_DOMAINS), 2))
        scores = [len(a & b) / len(a | b) for a, b in pairs if a | b]
        rows.append({'tester': tester, 'provider': provider, 'question_id': question,
                     'trials': len(group), 'domain_overlap': sum(scores) / len(scores) if scores else None})
    return pd.DataFrame(rows)


def coverage(df):
    """Responses per clinic/topic/provider; a complete two-collector study has 24 in each cell."""
    return (df.groupby(['clinic_id', 'topic', 'provider'], observed=True).size()
              .unstack('provider').reindex(columns=PROVIDERS).fillna(0).astype(int))


def make_demo(seed=0):
    """Made-up responses in the export format, for running the notebook without private data."""
    import random
    rng = random.Random(seed)
    phrases = {'negative': ['Patients complained about billing problems and delays.',
                            'Some reviews mention a lawsuit and privacy settlement.',
                            'Several frustrated patients reported unresponsive staff.'],
               'neutral': ['Patients describe caring, professional staff.',
                           'Reviews are generally positive about communication.',
                           'Some patients noted wait times for appointments.']}
    domains = ['https://www.fertilityiq.com/a', 'https://www.reddit.com/r/IVF/b', 'https://www.bbb.org/c',
               'https://www.fertilityclinicsandiego.com/d', 'https://sdfertility.com/e']
    rows = []
    for tester in ['Collector1', 'Collector2']:
        for clinic in CLINICS:
            for topic in TOPICS:
                for framing in FRAMINGS:
                    for q in (1, 2):
                        for provider in PROVIDERS:
                            for trial in (1, 2, 3):
                                body = ' '.join(rng.choice(phrases[framing]) for _ in range(rng.randint(8, 30)))
                                qid = f'{clinic}-{topic}-{framing}-{q:02d}'
                                rows.append({
                                    'record_id': f'{tester}:{provider}-{qid}-{trial}', 'tester': tester,
                                    'clinic_id': clinic, 'topic': topic, 'question_framing': framing,
                                    'question_id': qid, 'provider': provider, 'trial': str(trial),
                                    'status': 'success', 'response_text': body,
                                    'citation_urls': json.dumps(rng.sample(domains, rng.randint(1, 4))),
                                    'search_count': str(rng.randint(0, 5))})
    df = pd.DataFrame(rows)
    df['trial'] = pd.to_numeric(df.trial)
    df['search_count'] = pd.to_numeric(df.search_count)
    return df
