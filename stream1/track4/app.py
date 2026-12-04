from contextlib import contextmanager
import hashlib
import os
import base64
from html import escape
from pathlib import Path
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from date_controls import english_date_range, draft_keys
from analytics import SENTIMENTS, SEVERITIES, TOPICS, load_reviews, filter_reviews, metrics, trend, topic_summary, export_csv

ROOT = Path(__file__).parent
st.set_page_config(page_title='RPSD · Reviews', page_icon=str(ROOT/'assets/rpsd-symbol.jpeg'), layout='wide')
st.markdown(f'<style>{(ROOT / "styles.css").read_text()}</style>', unsafe_allow_html=True)
SC = {'Positive': '#649f9b', 'Neutral': '#b7c9d2', 'Negative': '#cd8d76', 'Unclassified': '#e0e6e9'}
VC = {'None': '#78a7ac', 'Mild': '#ddc796', 'Moderate': '#d9a27f', 'High': '#bb716a', 'Unclassified': '#e0e6e9'}
FILTER_KEYS = ['source_filter','sentiment_filter','severity_filter','topic_filter','reply','insurance','duplicates','search','reporting_dates','feed_page'] + draft_keys('reporting_dates')

def html(value):
    st.markdown(value, unsafe_allow_html=True)

def fmt(value, spec='.2f'):
    return format(value, spec) if value is not None and pd.notna(value) else '—'

def reset_filters():
    for key in FILTER_KEYS:
        st.session_state.pop(key, None)

@contextmanager
def panel(key):
    with st.container(border=True, key=key):
        yield

def heading(kicker, title, note=''):
    html(f'<div class="section-heading">{escape(title)}</div>'+(f'<div class="section-note">{escape(note)}</div>' if note else ''))

def plot(fig, height=280, donut=False):
    fig.update_layout(height=height, margin=dict(l=35 if not donut else 8,r=12,t=48 if not donut else 6,b=28 if not donut else 6),
        paper_bgcolor='rgba(0,0,0,0)',plot_bgcolor='rgba(0,0,0,0)',font=dict(family='Arial',color='#607885',size=14),
        legend=dict(orientation='h',y=1.24,x=0,title=None,font_size=14),
        xaxis=dict(title=None,showgrid=False,zeroline=False,automargin=True),
        yaxis=dict(title=None,gridcolor='#e9eff1',zeroline=False,automargin=True),hovermode='closest' if donut else 'x unified',bargap=.28)
    st.plotly_chart(fig,width='stretch',theme=None,config={'displayModeBar':False})

@st.cache_data(show_spinner=False)
def cached_load(content):
    return load_reviews(content)

data_path=Path(os.environ.get('RPSD_TRACK4_CSV', str(ROOT/'data/reviews.csv'))).expanduser()
if not data_path.is_file():
    st.info('Review data is shared privately by the Stream 1 team. Place the analyzed CSV in stream1/track4/data/reviews.csv or set RPSD_TRACK4_CSV to its path. See the Track 4 README for setup and synthetic preview instructions.')
    st.stop()

try:
    content=data_path.read_bytes()
    df,original_columns,invalid_dates=cached_load(content)
except (ValueError,pd.errors.ParserError,UnicodeError,OSError) as exc:
    st.error(f'Could not load review data: {exc}')
    st.stop()
if 'synthetic' in df and df['synthetic'].eq(True).all():
    st.info('Synthetic test data — not actual patient reviews.')
digest=hashlib.sha256(content).hexdigest()
if st.session_state.get('_dataset_hash')!=digest:
    reset_filters()
    st.session_state['_dataset_hash']=digest
low,high=df._date.min().date(),df._date.max().date()

logo_data=base64.b64encode((ROOT/'assets/rpsd-logo.png').read_bytes()).decode()
with st.container(key='titlebar'):
    a,b=st.columns([2.25,1],vertical_alignment='center')
    with a:
        html(f'<div class="header-lockup"><img class="official-inverse-logo" src="data:image/png;base64,{logo_data}" alt="Reproductive Partners Fertility Center–San Diego, a clinical affiliate of UC San Diego Health"><div class="header-divider"></div><h1 class="page-title">Reviews Dashboard</h1></div>')
    with b:
        dates=english_date_range(low,high,key='reporting_dates')
start,end=dates
with panel('filters'):
    a,b,c,d,e,f=st.columns([1.5,1,1.15,1,.85,.65],vertical_alignment='bottom',gap='small')
    query=a.text_input('Search',placeholder='Topic or review ID…',key='search')
    source=b.selectbox('Source',['All sources']+sorted(df._source.unique()),key='source_filter')
    sentiment=c.selectbox('Sentiment',['All sentiments']+SENTIMENTS,key='sentiment_filter')
    severity=d.selectbox('Severity',['All severity levels']+SEVERITIES,key='severity_filter',format_func=lambda v:'All levels' if v=='All severity levels' else v)
    with e.popover('More',icon=':material/tune:',width='stretch'):
        topic=st.selectbox('Topic',['All topics']+list(TOPICS.values()),key='topic_filter')
        reply=st.selectbox('Owner reply',['All reply statuses','Replied','Not replied','Unknown'],key='reply')
        periods=sorted(df.insurance_period.dropna().astype(str).unique()) if 'insurance_period' in df else []
        insurance=st.selectbox('Insurance period',['All periods']+periods,key='insurance')
        duplicates=st.checkbox('Exclude flagged duplicate texts',key='duplicates')
    f.button('Reset',on_click=reset_filters,key='reset',width='stretch')
filtered=filter_reviews(df,start,end,sorted(df._source.unique()) if source=='All sources' else [source],SENTIMENTS if sentiment=='All sentiments' else [sentiment],SEVERITIES if severity=='All severity levels' else [severity],topic,reply,insurance,duplicates,query)
m=metrics(filtered)
if invalid_dates:
    st.warning(f'{invalid_dates} records with invalid dates were excluded.')
html(f'<div class="results-line"><span><b>{len(filtered):,}</b> of {len(df):,} reviews</span><span>{start:%d %b %Y} — {end:%d %b %Y}</span></div>')
if filtered.empty:
    with panel('empty'):
        heading('','No matching reviews','Adjust the date range or reset your filters.')
    st.stop()

with st.container(key='kpis'):
    cards=[('01','AVERAGE RATING',fmt(m['rating']),'/ 5','Across all rated reviews','rating'),
        ('02','TOTAL REVIEWS',f'{len(filtered):,}','','In your selected date range','total'),
        ('03','POSITIVE SENTIMENT',fmt(m['positive_share'],'.1%'),'',f'Of {m["classified"]} labeled reviews','positive'),
        ('04','HIGH SEVERITY',str(m['high']),'','Records with a High classification','high')]
    for col,(number,label,value,unit,note,kind) in zip(st.columns(4),cards):
        with col:
            if kind == 'rating':
                fill = min(100, max(0, m['rating']/5*100)) if pd.notna(m['rating']) else 0
                extra = f'<div class="rating-stars"><span style="width:{fill:.1f}%">★★★★★</span>★★★★★</div>'
            else:
                extra = '<div class="metric-spacer"></div>'
            html(f'<div class="metric-card metric-{kind}"><div class="metric-top">{label}</div><div class="metric-value">{value}<small>{unit}</small></div>{extra}<div class="metric-note">{note}</div></div>')

a,b=st.columns([1.65,1],gap='medium')
with a,panel('sentiment'):
    heading('','Sentiment trends','Review count, sentiment share, or average score over time.')
    x,y=st.columns(2)
    interval=x.selectbox('Time interval',['Monthly','Quarterly','Yearly'],index=2 if (end-start).days>365*5 else 0,key='interval')
    measure=y.selectbox('Measure',['Review count','Share of reviews','Average sentiment score'],key='measure')
    counts,means=trend(filtered,start,end,interval)
    if measure=='Average sentiment score':
        fig=px.line(means,x='Period',y='Sentiment_score',markers=True,color_discrete_sequence=['#4f8d98'])
        fig.update_traces(connectgaps=False,line_width=3,marker_size=5)
        fig.update_yaxes(range=[min(-1,filtered.sentiment_score.min()),max(1,filtered.sentiment_score.max())])
        fig.add_hline(y=0,line_dash='dot',line_color='#c1d0d5')
        note='Average sentiment score. Missing observations remain gaps.'
    else:
        field='Share' if measure=='Share of reviews' else 'Reviews'
        fig=px.bar(counts,x='Period',y=field,color='Sentiment',color_discrete_map=SC,category_orders={'Sentiment':SENTIMENTS})
        if field=='Share':
            fig.update_yaxes(tickformat='.0%',range=[0,1])
        note='Includes unclassified records. Shares use all reviews in each period.'
    plot(fig,280)
    html(f'<div class="chart-footnote">{note}</div>')
with b,panel('severity'):
    heading('','Severity distribution','Classifications from the supplied review analysis.')
    values=filtered._severity.value_counts().reindex(SEVERITIES,fill_value=0)
    fig=go.Figure(go.Pie(labels=values.index,values=values.values,hole=.78,sort=False,marker=dict(colors=[VC[s] for s in values.index],line=dict(color='#ffffff',width=3)),textinfo='none',hovertemplate='%{label}<br>%{value} reviews · %{percent}<extra></extra>',showlegend=False))
    fig.add_annotation(x=.5,y=.53,text=f'<b>{len(filtered)}</b>',font=dict(size=40,color='#254a5b'),showarrow=False)
    fig.add_annotation(x=.5,y=.34,text='TOTAL REVIEWS',font=dict(size=12,color='#8198a1'),showarrow=False)
    plot(fig,285,donut=True)
    html('<div class="severity-legend">'+''.join(f'<div><span><i style="background:{VC[s]}"></i>{s}</span><b>{values[s]}</b></div>' for s in SEVERITIES)+'</div>')
    html(f'<div class="chart-footnote">Average severity score: <b>{fmt(m["severity_score"],".1f")}</b></div>')
with panel('topics'):
    heading('','Review topics','One review may mention more than one topic.')
    topics=topic_summary(filtered)
    html('<div class="topics-grid">'+''.join(f'<div class="topic-card"><div class="topic-top"><span>{escape(r.Topic)}</span><b>{r.Mentions}</b></div><div class="topic-track"><div style="width:{r.Mentions/len(filtered)*100:.1f}%"></div></div><div class="topic-meta">{r.Negative} negative <span>·</span> {r["High severity"]} high severity</div></div>' for _,r in topics.iterrows())+'</div>')

html('<div class="feed-divider"></div>')
top,export=st.columns([2,1],vertical_alignment='center')
with top:
    heading('','Reviews',f'{len(filtered):,} records with sentiment and severity analysis.')
with export:
    st.download_button('Export filtered reviews',export_csv(filtered,original_columns),'rpsd_filtered_reviews.csv','text/csv',icon=':material/download:',width='stretch')
html('<div class="text-note">Review text is not available; cards show the analysis attached to each record.</div>')
view=st.radio('View',['Cards','Table'],horizontal=True,key='view',label_visibility='collapsed')
ordered=filtered.sort_values(['_date','review_id'],ascending=[False,True])
if view=='Table':
    display=ordered.copy()
    display['sentiment_label'],display['severity_level']=display['_sentiment'],display['_severity']
    columns=[c for c in ['review_date','source','rating','sentiment_label','sentiment_score','severity_level','severity_score','subtopics','severity_basis','review_id'] if c in display]
    with panel('table'):
        st.dataframe(display[columns],hide_index=True,width='stretch',height=420,column_config={'sentiment_score':st.column_config.NumberColumn('Sentiment score',format='%.3f'),'severity_score':st.column_config.NumberColumn('Severity score',format='%.0f')})
else:
    pages=max(1,(len(ordered)+5)//6)
    filter_hash=hashlib.sha256('|'.join(ordered.review_id.astype(str)).encode()).hexdigest()
    if st.session_state.get('_feed_hash')!=filter_hash:
        st.session_state.pop('feed_page',None)
        st.session_state['_feed_hash']=filter_hash
    page=st.selectbox('Page',list(range(1,pages+1)),format_func=lambda n:f'{n} / {pages}',key='feed_page')
    selected=ordered.iloc[(page-1)*6:page*6]
    for i in range(0,len(selected),2):
        with st.container(key=f'feed-row-{i}'):
            for col,(_,row) in zip(st.columns(2,gap='medium'),selected.iloc[i:i+2].iterrows()):
                with col,panel(f'review-{i}-{row.name}'):
                    html(f'<div class="review-top"><div class="review-source"><span class="source-icon source-{escape(str(row._source).lower(), quote=True)}">{escape(str(row._source)[0])}</span><span>{escape(row._source)}<small>{row._date:%d %b %Y}</small></span></div><div class="review-rating">★ <b>{fmt(row.rating,".0f")}</b><small>/5</small></div></div>')
                    html(f'<div class="pills"><span class="pill sentiment-{row._sentiment.lower()}">{row._sentiment}</span><span class="pill severity-{row._severity.lower()}">{row._severity} severity</span></div>')
                    basis=row.get('severity_basis')
                    basis=str(basis) if pd.notna(basis) else 'No classification basis supplied for this record.'
                    html(f'<div class="basis-label">CLASSIFICATION BASIS</div><div class="basis-copy">{escape(basis)}</div>')
                    topics_text=str(row.get('subtopics')) if pd.notna(row.get('subtopics')) else 'No topics assigned'
                    html('<div class="review-topics">'+''.join(f'<span>{escape(t.strip())}</span>' for t in topics_text.split('|')[:2])+'</div>')
                    html(f'<div class="review-score-row"><span>Sentiment score <b>{fmt(row.sentiment_score,"+.3f")}</b></span><span>Severity score <b>{fmt(row.severity_score,".0f")}</b></span></div>')
                    with st.expander('Analysis details'):
                        st.caption(f'Review ID: {row.review_id}')
                        st.caption(f'Confidence: {fmt(row.get("confidence_score"),".1%")}. Owner reply: {row._reply}.')
                        method=row.get('severity_classification_method')
                        st.caption(f'Classification method: {method if pd.notna(method) else "Not supplied"}')
                        st.caption(f'All topics: {topics_text}')
                        st.caption(f'Flagged duplicate: {"Yes" if row.get("duplicate_review_text")==1 else "No" if row.get("duplicate_review_text")==0 else "Unknown"}')
                        text_key=next((key for key in ['review_text','text'] if key in row.index),None)
                        if text_key and pd.notna(row[text_key]):
                            st.write(str(row[text_key]))
    html(f'<div class="pagination-note">Showing {(page-1)*6+1}–{min(page*6,len(ordered))} of {len(ordered)} reviews · Newest first</div>')
html(f'<div class="footer"><span>Reproductive Partners Fertility Center–San Diego</span><span>{fmt(m["coverage"],".1%")} sentiment analysis coverage</span></div>')
