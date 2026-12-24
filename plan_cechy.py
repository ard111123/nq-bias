"""plan_cechy.py: świece 5m + VIX + kalendarz → tabela (dzień, sesja) z cechami znanymi PRZED startem sesji i z wynikiem."""
import warnings
import numpy as np, pandas as pd
import kalendarz as KAL
S={'asia':(0,72),'lon':(96,132),'nyam':(186,216),'nypm':(234,264)}      # numery świec 5m od 18:00 NY
PRE={'asia':(-24,0),'lon':(72,94),'nyam':(132,184),'nypm':(216,232)}    # okno między sesjami, z zapasem 10 min
ORD=['asia','lon','nyam','nypm']
def mats(d):
    t=d.index+pd.Timedelta(hours=6); day=t.normalize(); m=(t.hour*60+t.minute)//5
    u,di=np.unique(day.values,return_inverse=True); M={}
    for k,c in zip('OHLC',['open','high','low','close']):
        a=np.full((len(u),288),np.nan); a[di,m]=d[c].values; M[k]=a
    u=pd.DatetimeIndex(u); w=u.dayofweek<5
    return u[w],{k:v[w] for k,v in M.items()}
def kal(u,rel):
    """kalendarz: wszystko znane z góry (święta i dni skrócone z kalendarz.py)"""
    f=pd.DataFrame(index=u); f['swieto']=[KAL.zamkniete(x.date()) or KAL.swieto_usa(x.date()) for x in u]; f['skrocony']=[KAL.polowka(x.date()) for x in u]; f['zwykly']=~(f.swieto|f.skrocony)
    td=pd.bdate_range(u[0]-pd.Timedelta(days=20),u[-1]+pd.Timedelta(days=20)); td=td[[not (KAL.zamkniete(x.date()) or KAL.swieto_usa(x.date())) for x in td]]
    rel=rel.copy(); rel['date']=pd.to_datetime(rel.date)
    for e in ('CPI','NFP','PCE','FOMC'):
        x=pd.Series(td.isin(rel[rel.event==e].date),index=td)
        for n,k in (('dzis',0),('jutro',-1),('wczoraj',1)): f[f'{e}_{n}']=x.shift(k).reindex(u).fillna(False).astype(bool)
    f['wazne_dzis']=f.CPI_dzis|f.NFP_dzis|f.FOMC_dzis
    for i,n in enumerate(['pon','wt','sr','czw','pt']): f[n]=u.dayofweek==i
    mth=pd.Series(td.month,index=td); f['przelom_mies']=((mth!=mth.shift(-1))|(mth!=mth.shift(1))).reindex(u).fillna(False).astype(bool)
    return f
def asof(s,u,exact=False):
    """ostatnia wartość sprzed dnia d (bez d)"""
    s=s.dropna(); i=s.index.searchsorted(u,side='right' if exact else 'left')-1
    return pd.Series(np.where(i>=0,s.values[np.clip(i,0,None)],np.nan) if len(s) else np.nan,index=u)
def past(s,zw,fn,exact=False): return asof(fn(s[zw].dropna()),s.index,exact)
def pct60(s,zw):
    """percentyl dzisiejszej wartości wśród 60 poprzednich zwykłych sesji"""
    z=s[zw].dropna(); v=z.values; out=np.full(len(s),np.nan); i=z.index.searchsorted(s.index); x=s.values
    if len(v)>=30:
        for a in range(len(s)):
            if i[a]>=30 and x[a]==x[a]: out[a]=(v[max(0,i[a]-60):i[a]]<=x[a]).mean()
    return pd.Series(out,index=s.index)
def tabela(d5,vix,v9,v3,rel,zn=None,stub=None):
    """d5: świece 5m, indeks czas NY bez strefy. stub: dzień do prognozy (jeśli jeszcze bez świec)."""
    if stub is not None and pd.Timestamp(stub)-pd.Timedelta(hours=6)>d5.index[-1]:
        c=d5.close.iloc[-1]; d5=pd.concat([d5,pd.DataFrame(dict(open=np.nan,high=np.nan,low=np.nan,close=np.nan),index=[pd.Timestamp(stub)-pd.Timedelta(hours=6)])])
    warnings.simplefilter("ignore")
    u,M=mats(d5); H,L,O=M['H'],M['L'],M['O']; has=np.isfinite(M['C']); n=len(u); K=kal(u,rel); zw=K.zwykly
    Cf=pd.Series(M['C'].ravel()).ffill().values.reshape(n,288)
    def hl(a,b):
        if a<0:   # koniec poprzedniego dnia
            h=np.nanmax(np.c_[H[:,252:276],np.full(n,-np.inf)],1); l=np.nanmin(np.c_[L[:,252:276],np.full(n,np.inf)],1); h=pd.Series(h,index=u).shift(1).values; l=pd.Series(l,index=u).shift(1).values
        else: h=np.nanmax(np.c_[H[:,a:b],np.full(n,-np.inf)],1); l=np.nanmin(np.c_[L[:,a:b],np.full(n,np.inf)],1)
        h=np.where(np.isfinite(h),h,np.nan); l=np.where(np.isfinite(l),l,np.nan); return pd.Series(h,index=u),pd.Series(l,index=u)
    lr=lambda h,l:np.log(1e4*(h-l).clip(lower=1e-9)/((h+l)/2)).where(h>l)
    B={}
    for s,(a,b) in S.items():
        h,l=hl(a,b); ok=has[:,a:b].mean(1)>=.9; h=h.where(ok);l=l.where(ok); r=(h-l)
        o=pd.Series(pd.DataFrame(O[:,a:b]).bfill(axis=1).values[:,0],index=u).where(ok); c=pd.Series(Cf[:,b-1],index=u).where(ok)
        x=np.log(np.where(has[:,a:b],Cf[:,a:b],np.nan)); dx=np.diff(x,axis=1); rv=np.log(1e4*np.sqrt(np.nansum(dx**2,1))+1e-9); path=np.nansum(np.abs(np.diff(Cf[:,a:b],axis=1)),1)
        mid=((h+l)/2).values[:,None]; sg=np.sign(np.where(has[:,a:b],Cf[:,a:b],np.nan)-mid); sg=pd.DataFrame(sg).replace(0,np.nan).ffill(axis=1).values; cr=(np.diff(sg,axis=1)!=0)&np.isfinite(np.diff(sg,axis=1))
        B[s]=pd.DataFrame(dict(h=h,l=l,o=o,c=c,lr=lr(h,l),rv=pd.Series(rv,index=u).where(ok),tr=((c-o).abs()/r),er=(c-o).abs()/path,cross=pd.Series(cr.sum(1),index=u).where(ok)))
        B[s]['pr']=pct60(B[s].lr,zw)
        for m,k in ((30,6),(60,12)):
            hh,ll=hl(a,a+k); B[s][f'e{m}']=lr(hh,ll)
    rh,rl=hl(186,264); rh=rh.where(zw); rl=rl.where(zw); rc=pd.Series(Cf[:,263],index=u).where(rh.notna()); ro=B['nyam'].o
    dh,dl=hl(0,276); dh=dh.where(B['nypm'].h.notna()&zw); dl=dl.where(dh.notna()); dlr=lr(dh,dl); dpr=pct60(dlr,zw)
    pdh,pdl=asof(rh,u),asof(rl,u)
    nr7=(dlr.dropna()==dlr.dropna().rolling(7).min()); q=pd.DataFrame(dict(h=dh,l=dl)).dropna(); ins=(q.h<q.h.shift(1))&(q.l>q.l.shift(1))
    rtr=((rc-ro).abs()/(rh-rl)); dtr=(rtr>=.6)&(dpr>=.7)
    vx=np.log(vix); T=[]
    for j,s in enumerate(ORD):
        a,b=S[s]; f=K.copy(); y=B[s]; f['ses']=s; f['ref_px']=pd.Series(np.r_[np.nan,Cf.ravel()[:-1]].reshape(n,288)[:,a-2 if a else 0],index=u)
        # wynik
        f['y_lr']=y.lr; f['y_pr']=y.pr; f['y_tr']=y.tr; f['y_er']=y.er; f['y_cross']=y.cross; f['y_up']=np.sign(y.c-y.o); f['y_pts']=y.h-y.l
        # progi z 60 poprzednich
        for q_,n_ in ((.3,'q30'),(.5,'q50'),(.7,'q70')): f[n_]=past(y.lr,zw,lambda z:z.rolling(60,min_periods=30).quantile(q_))
        # HAR
        for v in ('lr','rv'):
            f[v+'1']=past(y[v],zw,lambda z:z); f[v+'5']=past(y[v],zw,lambda z:z.rolling(5,min_periods=3).mean()); f[v+'22']=past(y[v],zw,lambda z:z.rolling(22,min_periods=12).mean())
        P=[]
        for k in (1,2,3):
            jj=j-k; ps=ORD[jj%4]; P.append((ps,jj>=0))
            for v in ('lr','rv','pr','tr'): f[f'p{k}_{v}']=B[ps][v] if jj>=0 else asof(B[ps][v],u)
            # wielkość poprzedniej sesji względem jej własnej normy 22 dni
            m22=past(B[ps].lr,zw,lambda z:z.rolling(22,min_periods=12).mean()); f[f'p{k}_rel']=(B[ps].lr-m22) if jj>=0 else asof(B[ps].lr-m22,u)
        h,l=hl(*PRE[s]); pre=lr(h,l); f['pre']=pre; f['pre_rel']=pre-past(pre,zw,lambda z:z.rolling(22,min_periods=12).mean()); f['pre_pr']=pct60(pre,zw)
        ph,pl=(B[P[0][0]].h,B[P[0][0]].l) if P[0][1] else (asof(B[P[0][0]].h,u),asof(B[P[0][0]].l,u))
        f['y_in']=((y.h<=ph)&(y.l>=pl)).astype(float).where(y.h.notna()&ph.notna()); hit=((y.h>ph)&(y.o<=ph))|((y.l<pl)&(y.o>=pl))|((y.h>pdh)&(y.o<=pdh))|((y.l<pdl)&(y.o>=pdl)); f['y_nic']=(~hit).astype(float).where(y.h.notna()&ph.notna()&pdh.notna())
        for q_ in ORD: 
            f[q_+'_pr']=B[q_].pr if ORD.index(q_)<j else asof(B[q_].pr.where(zw),u); f[q_+'_tr']=B[q_].tr if ORD.index(q_)<j else asof(B[q_].tr.where(zw),u)
        f['dzis_asia']=j>0
        if j:
            nh,nl=hl(0,a-2); f['zuz']=lr(nh,nl)-past(dlr,zw,lambda z:np.log(np.exp(z).rolling(20,min_periods=10).median())); f['zuz_pr']=pct60(f.zuz,zw)
            f['noc_pdh']=nh>pdh; f['noc_pdl']=nl<pdl; f['asia_pdhl']=(B['asia'].h>pdh)|(B['asia'].l<pdl)
        else: f['zuz']=0.; f['zuz_pr']=np.nan; f['noc_pdh']=f['noc_pdl']=f['asia_pdhl']=False
        # wczoraj
        f['w_pr']=asof(dpr,u); f['w_inside']=asof(ins.astype(float),u)==1; f['w_nr7']=asof(nr7.astype(float),u)==1; f['w_trend']=asof(dtr.where(dpr.notna()).astype(float),u)==1
        for k in (5,20):
            hh=asof(dh.dropna().rolling(k,min_periods=3).max(),u); ll=asof(dl.dropna().rolling(k,min_periods=3).min(),u); f[f'poz{k}']=(f.ref_px-ll)/(hh-ll)
        f['lvix']=asof(np.log(vix),u); f['dvix']=asof(np.log(vix).diff(),u); f['vixpr']=asof(vix.rolling(60).rank(pct=True),u); r9=(v9/vix.reindex(v9.index)); r3=(vix.reindex(v3.index)/v3); f['r9']=asof(r9,u); f['r3']=asof(r3,u)
        if zn is not None: f['zn_pr']=asof((np.log(zn.High/zn.Low)).rolling(60).rank(pct=True),u)
        f['e30']=y.e30; f['e60']=y.e60
        T.append(f)
    T=pd.concat(T); T.index.name='d'; return T
