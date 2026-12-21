"""唐若怀 · npm CLI 下载观察。默认使用固定快照，--fetch 重取同一时间段。"""
import json, sqlite3, sys, subprocess
from pathlib import Path
from urllib.parse import quote
import pandas as pd
import numpy as np
from sklearn.ensemble import IsolationForest

ROOT = Path(__file__).resolve().parent
PACKAGES = dict(Codex='@openai/codex', Claude='@anthropic-ai/claude-code',
                Gemini='@google/gemini-cli', OpenCode='opencode-ai')
DATES = pd.date_range('2026-01-01','2026-11-30').strftime('%Y-%m-%d').tolist()

def read(tool, package, fetch=False):
    path = ROOT/'raw'/f'{tool}.json'
    url = 'https://api.npmjs.org/downloads/range/2026-01-01:2026-11-30/'+quote(package,safe='@')
    data = json.loads(subprocess.check_output(['curl','-fsSL','--retry','3',url]) if fetch else path.read_bytes())
    frame = pd.DataFrame(data['downloads']).sort_values('day')
    if (data['package'] != package or frame.day.tolist()!=DATES
        or not pd.api.types.is_integer_dtype(frame.downloads) or frame.downloads.min()<0):
        raise ValueError(f'Invalid daily series: {tool}')
    if fetch:
        path.write_text(json.dumps(data))
    return frame.assign(tool=tool)

def detect(df):
    # Compare with the previous four matching weekdays. Exclude cold start.
    history = df.downloads.shift(7)
    base = pd.concat([history.shift(i*7) for i in range(4)],axis=1).median(axis=1,skipna=False)
    ratio = (df.downloads+1)/(base+1)
    x = np.log(ratio.dropna()).to_frame('weekday_residual')
    model = IsolationForest(n_estimators=200,random_state=42,contamination=0.02)
    flags = pd.Series(model.fit_predict(x)==-1,index=x.index)
    return df.assign(ratio=ratio,flag=flags.reindex(df.index,fill_value=False))

def run(fetch=False):
    daily = pd.concat([detect(read(k,v,fetch)) for k,v in PACKAGES.items()],ignore_index=True)
    with sqlite3.connect(':memory:') as db:
        daily.to_sql('daily',db,index=False)
        m = pd.read_sql((ROOT/'monthly.sql').read_text(),db)
        m.to_sql('monthly',db,index=False)
        parts = pd.read_sql((ROOT/'compare.sql').read_text(),db)
        weeks = pd.read_sql((ROOT/'weeks.sql').read_text(),db)
    # Each month contributes exactly three of each weekday.
    month_keys = ['tool', daily.day.str[:7].rename('month')]
    last21 = daily.sort_values('day').groupby(month_keys).tail(21)
    reference = last21.groupby(['tool',last21.day.str[:7]]).downloads.sum()
    assert list(reference.index) == list(zip(weeks.tool,weeks.month))
    np.testing.assert_array_equal(weeks.volume, reference)
    np.testing.assert_allclose(weeks.growth,reference.groupby(level=0).pct_change())
    weeks.to_csv(ROOT/'weeks.csv', index=False)
    # Independent checks on all pairs, including the 28/30/31-day boundaries.
    for k,sub in parts.groupby('k'):
        early = daily.day.str[-2:].astype(int)<=k
        def monthly(mask, agg):
            df=daily[mask]
            return df.groupby(['tool',df.day.str[:7]]).downloads.agg(agg)
        begin = monthly(early,'sum').groupby(level=0).diff().dropna()
        rest = monthly(~early,'mean').groupby(level=0).pct_change().dropna()
        assert list(begin.index)==list(zip(sub.tool,sub.month))
        np.testing.assert_allclose(sub.early_change,begin)
        np.testing.assert_allclose(sub.rest_growth,rest)
    parts.to_csv(ROOT/'compare.csv',index=False)
    groups = daily.groupby(['tool',daily.day.str[:7]])
    check = groups.downloads.agg(['sum','median'])
    np.testing.assert_allclose(check,m[['total','typical']])
    np.testing.assert_allclose(check.groupby(level=0).pct_change(),m[['growth','shift']])
    daily.to_csv(ROOT/'daily.csv',index=False)
    m.to_csv(ROOT/'monthly.csv',index=False)
    lines = ['# 下载异常复核清单','', '总量与日中位数方向相反的月份','']
    for row in m[m.growth*m['shift']<0].itertuples():
        lines.append(f'- {row.tool} {row.month} ｜总量 {row.growth:+.2%}，日中位数 {row.shift:+.2%}')
    lines += ['', '## 模型标记的日期（倍数相对过去四周同星期几的中位数，加一平滑）','']
    for row in daily[daily.flag].itertuples():
        lines.append(f'- {row.day} {row.tool} · {row.downloads:,} 次 · {row.ratio:.2f} 倍')
    (ROOT/'brief.md').write_text('\n'.join(lines)+'\n',encoding='utf8')
    print(len(daily),len(m),daily.flag.sum())
    print(m.query("tool=='Codex' and month in ['2026-05','2026-06']"))
    print(daily.query("tool=='Codex' and day.str.startswith('2026-05')").iloc[6:].downloads.mean())
if __name__=='__main__':
    run('--fetch' in sys.argv)
