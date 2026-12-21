"""唐若怀 | Walk-forward screening and descriptive release-window comparisons."""
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
ROOT=Path(__file__).resolve().parent
def roll(df):
    df=df.sort_values('day').reset_index(drop=True)
    y=df.downloads
    weekday=pd.concat([y.shift(k) for k in (7,14,21,28)],axis=1).median(axis=1,skipna=False)
    z=np.log((y+1)/(weekday+1))
    assert z.first_valid_index()==28 and not z.iloc[28:].isna().any()
    result=[]
    for start in range(84,len(df),7):
        train=z.iloc[start-56:start].to_numpy()
        test=z.iloc[start:start+7].to_numpy()
        lo,hi=np.quantile(train,[.25,.75])
        anomaly=IsolationForest(n_estimators=100,contamination=.02,random_state=42).fit(train[:,None])
        frame=df.iloc[start:start+7][['day','tool','downloads']].copy()
        frame['train_until']=df.day.iloc[start-1]
        frame['ratio']=np.exp(test)
        frame['mean3sd']=abs(test-train.mean())>3*train.std(ddof=1)
        frame['iqr']=(test<lo-1.5*(hi-lo))|(test>hi+1.5*(hi-lo))
        frame['forest']=anomaly.predict(test[:,None])==-1
        result.append(frame)
    return pd.concat(result)
def run():
    d=pd.read_csv(ROOT/'daily.csv')
    flags=pd.concat([roll(g) for _,g in d.groupby('tool')])
    assert (flags.day>flags.train_until).all() and len(flags)==1000
    flags.to_csv(ROOT/'walkforward.csv',index=False,float_format='%.6f')
    methods=['mean3sd','iqr','forest']
    print('flags',flags.groupby('tool')[methods].sum())
    print(flags.query("tool=='Codex' and '2026-04-30'<=day<='2026-05-07'").to_string(index=False))
    wide=d.pivot(index='day',columns='tool',values='downloads').sort_index()
    wide.index=pd.to_datetime(wide.index)
    (wide.div(wide.sum(axis=1),axis=0).resample('MS').mean()).to_csv(ROOT/'mean_daily_share.csv',float_format='%.6f')
    # Distinct release dates, day 0 through day 6 vs previous seven days.
    events=pd.read_csv(ROOT/'releases.csv')
    reports=[]
    for day in sorted(set(events.npm_utc.str[:10])):
        i=wide.index.get_loc(pd.Timestamp(day))
        if i<7 or i+7>len(wide):continue
        before,after=wide.iloc[i-7:i].sum(),wide.iloc[i:i+7].sum()
        row={'day':day,'before':before.Codex,'after':after.Codex,
             'share':after.Codex/after.sum()}
        row.update((after/before).to_dict());reports.append(row)
    windows=pd.DataFrame(reports)
    windows.to_csv(ROOT/'windows.csv',index=False,float_format='%.7f')
    print('events / median',len(windows),windows.Codex.median())
    print(windows.nlargest(4,'Codex').to_string(index=False))
    print(windows.query("day=='2026-05-07'").to_string(index=False))
if __name__=='__main__':run()
