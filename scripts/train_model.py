# Datenstand: runtime.trainedAt 2026-11-14T18:27:21. Original aus Commit d2eac46.
# In model/ ablegen. Python + numpy==2.3.5. Eingaben: ../public/data/main.json und round-N.json
# aus demselben Commit. Schreibt predictions.json in dieses Datenverzeichnis.
# Reproduktion: alle JSON-Felder einschließlich noiseSamples identisch (OPENBLAS_NUM_THREADS=1).
# 172 Merkmale; warmup/tuning/calibration/test = 36/18/25/20; lambda=400; df=10.
"""Chronological, regularized score model and observational stress scenarios.
Rebuild from the frozen HBL export; no external data or bookmaker feed.
"""
from pathlib import Path
from datetime import datetime
import json,re,math,collections
import numpy as np
import os
BASE=Path(__file__).resolve().parents[1];ROOT=Path(os.environ.get('DATA_DIR',BASE/'site/data'));D=json.loads((ROOT/'main.json').read_text())
TEAMS={t['id']:t for t in D['teams']};TIDS=list(TEAMS);TIDX={t:i for i,t in enumerate(TIDS)};PEOPLE={p['id']:p for p in D['players']};ROSTER={(r['team'],r['player']):r for r in D['roster']}
METRICS={m['id']:m for m in D['metrics']};KEYS=[k for k in METRICS if k not in ('games','handballPerformanceIndex','timePlayedPerMatch')]
GAMES=sorted([g for g in D['matches'] if g['status']=='CONFIRMED' and g['anwurf_utc'] and g['heimtore'] is not None and g['auswaertstore'] is not None],key=lambda g:(g['anwurf_utc'],g['spiel_id']))
ROUNDS={r:json.loads((ROOT/f'round-{r}.json').read_text()) for r in D['rounds']}
RLOOK={r:{typ:{(x['team'],x.get('player')):x['stats'] for x in ds[typ]} for typ in ('field','keeper','team')} for r,ds in ROUNDS.items()}
HLOOK={r:{p['dc_id']:p for p in ds['hpi']} for r,ds in ROUNDS.items()}
def sec(v):
 if isinstance(v,(int,float)):return float(v)
 if not isinstance(v,str):return np.nan
 m=re.fullmatch(r'PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+(?:\.\d+)?)S)?',v)
 return sum(float(x or 0)*f for x,f in zip(m.groups(),[3600,60,1])) if m else np.nan
def finite(v):return isinstance(v,(int,float)) and math.isfinite(v)
def mean(v,default=np.nan):
 v=[x for x in v if finite(x)];return float(np.mean(v)) if v else default
def statgroup(k):
 if k in ('distanceTotal','speedMax','timeBallPossession','timeOnPlayingField','timePlayedPerMatch'):return 'Tracking & Spielzeit'
 if k.startswith('goalKeeper'):return 'Torhüter & Abwehr'
 if k in ('blocks','steals','technicalFaults','twoMinuteSuspensions','blueCards','redCards','yellowCards'):return 'Abwehr & Ballkontrolle'
 return 'Abschluss & Angriff'
EVENTS={t:[] for t in TIDS};PLAYER_EVENTS=collections.defaultdict(list);EVENT_MAP={}
for g in GAMES:
 r=g['spieltag'];rs=RLOOK.get(r,{});hp=HLOOK.get(r,{})
 for home,tid,opp,gf,ga in [(True,g['homeId'],g['awayId'],g['heimtore'],g['auswaertstore']),(False,g['awayId'],g['homeId'],g['auswaertstore'],g['heimtore'])]:
  ts=rs.get('team',{}).get((tid,None),{});players=[]
  for (t,p),s in rs.get('field',{}).items():
   if t!=tid:continue
   pos=ROSTER.get((tid,p),{}).get('position');h=hp.get(p);hval=(h or {}).get('index',{}).get('avg')
   pe={'player':p,'team':tid,'position':pos,'hpi':hval,'stats':s,'date':g['anwurf_utc'],'round':r,'opponent':opp,'gf':gf,'ga':ga,'game':g['spiel_id']};players.append(pe);PLAYER_EVENTS[(tid,p)].append(pe)
  fs={}
  for k in KEYS:
   if finite(ts.get(k)):fs[k]=float(ts[k]);continue
   relevant=[p for p in players if p['position']=='G'] if k.startswith('goalKeeper') else players
   source='keeper' if k.startswith('goalKeeper') else 'field';vals=[];weights=[]
   for p in relevant:
    s=rs.get(source,{}).get((tid,p['player']),{});v=s.get(k)
    if isinstance(v,str) and k.startswith('time'):v=sec(v)
    if finite(v):vals.append(float(v));weights.append(max(sec(p['stats'].get('timeOnPlayingField')) if finite(sec(p['stats'].get('timeOnPlayingField'))) else 0,1))
   if not vals:fs[k]=np.nan
   elif k=='speedMax':fs[k]=max(vals)
   elif 'Accuracy' in k or k=='goalKeeperShotsPerGoalsAgainst':fs[k]=float(np.average(vals,weights=weights))
   else:fs[k]=sum(vals)
  ph=[p['hpi'] for p in players if finite(p['hpi']) and p['position']!='G'];gh=[p['hpi'] for p in players if finite(p['hpi']) and p['position']=='G']
  fs.update(hpiField=mean(ph),hpiTop3=mean(sorted(ph,reverse=True)[:3]),hpiKeeper=mean(gh),hpiSpread=float(np.std(ph)) if ph else np.nan,playerGoalsTop3=sum(sorted([p['stats'].get('goalsScored',0) for p in players if p['position']!='G' and finite(p['stats'].get('goalsScored'))],reverse=True)[:3]),playerAssistsTop3=sum(sorted([p['stats'].get('assists',0) for p in players if p['position']!='G' and finite(p['stats'].get('assists'))],reverse=True)[:3]))
  e={'game':g['spiel_id'],'date':g['anwurf_utc'],'team':tid,'opponent':opp,'home':home,'gf':gf,'ga':ga,'round':r,'features':fs,'players':players};EVENTS[tid].append(e);EVENT_MAP[(g['spiel_id'],tid)]=e
PKEYS=KEYS+['hpiField','hpiTop3','hpiKeeper','hpiSpread','playerGoalsTop3','playerAssistsTop3']
PROFILE_KEYS=['gf','ga','formGF','formGA','goalStd','allowedStd','homeGF','awayGF']+PKEYS
FEATURES=[('attack:'+t,'Teamstärke') for t in TIDS]+[('defence:'+t,'Teamstärke') for t in TIDS]+[('home','Heimvorteil & Erholung'),('restDiff','Heimvorteil & Erholung'),('sampleOwn','Ergebnishistorie'),('sampleOpp','Ergebnishistorie')]
for role in ['own','opp']:
 for k in PROFILE_KEYS:FEATURES.append((role+':'+k,'Ergebnishistorie' if k in PROFILE_KEYS[:8] else 'Spieler & HPI' if k.startswith(('hpi','player')) else statgroup(k)))
P=len(FEATURES)
def before(t,date):return [e for e in EVENTS[t] if e['date']<date]
def profile(events):
 out={'gf':mean([e['gf'] for e in events]),'ga':mean([e['ga'] for e in events]),'formGF':mean([e['gf'] for e in events[-3:]]),'formGA':mean([e['ga'] for e in events[-3:]]),'goalStd':float(np.std([e['gf'] for e in events],ddof=1)) if len(events)>1 else np.nan,'allowedStd':float(np.std([e['ga'] for e in events],ddof=1)) if len(events)>1 else np.nan,'homeGF':mean([e['gf'] for e in events if e['home']]),'awayGF':mean([e['gf'] for e in events if not e['home']])}
 for k in PKEYS:out[k]=mean([e['features'].get(k) for e in events])
 return out
CUTOFF=D['meta']['abruf_utc'][:19]
CURRENT={t:profile(EVENTS[t]) for t in TIDS}
def design(t,o,home,date,latest=False):
 et=EVENTS[t] if latest else before(t,date);eo=EVENTS[o] if latest else before(o,date);pt=CURRENT[t] if latest else profile(et);po=CURRENT[o] if latest else profile(eo)
 def rest(es):
  if not es or not date:return 7.
  return min(14.,max(0.,(datetime.fromisoformat(date)-datetime.fromisoformat(es[-1]['date'])).total_seconds()/86400))
 x=np.zeros(P);x[TIDX[t]]=1;x[len(TIDS)+TIDX[o]]=1;x[2*len(TIDS):2*len(TIDS)+4]=[1 if home else 0,rest(et)-rest(eo),len(et),len(eo)];x[2*len(TIDS)+4:]=[pt[k] for k in PROFILE_KEYS]+[po[k] for k in PROFILE_KEYS];return x
X=np.array([design(t,o,h,g['anwurf_utc']) for g in GAMES for t,o,h in [(g['homeId'],g['awayId'],True),(g['awayId'],g['homeId'],False)]]);Y=np.array([v for g in GAMES for v in [g['heimtore'],g['auswaertstore']]],float)
class Model:
 def __init__(self,x,y,alpha):
  self.alpha=alpha;self.mu=np.array([mean(x[:,j],0) for j in range(P)]);z=np.where(np.isfinite(x),x,self.mu);self.center=z.mean(axis=0);self.scale=z.std(axis=0);self.scale[:2*len(TIDS)+1]=1;self.scale[self.scale<1e-7]=1;z=(z-self.center)/self.scale
  if alpha==0:z[:,2*len(TIDS)+4:]=0
  self.active=(z.std(axis=0)>1e-7);pen=np.full(P,float(alpha or 100));pen[:2*len(TIDS)]=4;pen[2*len(TIDS):2*len(TIDS)+4]=[2,30,40,40];self.intercept=float(np.mean(y));self.beta=np.linalg.solve(z.T@z+np.diag(pen),z.T@(y-self.intercept))
 def contributions(self,x):
  z=(np.where(np.isfinite(x),x,self.mu)-self.center)/self.scale
  if self.alpha==0:z[2*len(TIDS)+4:]=0
  return z*self.beta
 def predict(self,x):return np.clip(self.intercept+self.contributions(x).sum(axis=-1),12,48)
def past_indices(g):return [2*i+j for i,x in enumerate(GAMES) if x['anwurf_utc']<g['anwurf_utc'] for j in [0,1]]
WARM=36;TUNE=18;TEST=20;CAL_START=WARM+TUNE;TEST_START=len(GAMES)-TEST
assert TEST_START>CAL_START+15
candidates={};tune_predictions={}
for alpha in [0,100,400]:
 pred=[]
 for i in range(WARM,CAL_START):
  idx=past_indices(GAMES[i]);m=Model(X[idx],Y[idx],alpha);pred.append([float(m.predict(X[2*i])),float(m.predict(X[2*i+1]))])
 arr=np.array(pred);y=Y[2*WARM:2*CAL_START].reshape(-1,2);score=float(np.mean(np.abs((y[:,0]-y[:,1])-(arr[:,0]-arr[:,1]))));candidates[str(alpha)]={'marginMAE':score,'scoreMAE':float(np.mean(abs(y-arr)))};tune_predictions[alpha]=arr
ALPHA=int(min([k for k in candidates if k!='0'],key=lambda k:candidates[k]['marginMAE']))
print('selected',ALPHA,candidates,flush=True)
OOS=[]
for i in range(WARM,len(GAMES)):
 idx=past_indices(GAMES[i]);m=Model(X[idx],Y[idx],ALPHA);pred=np.array([m.predict(X[2*i]),m.predict(X[2*i+1])]);actual=Y[2*i:2*i+2];OOS.append({'i':i,'prediction':pred,'actual':actual,'residual':actual-pred,'trainGames':len(idx)//2})
CAL=[x for x in OOS if CAL_START<=x['i']<TEST_START];HOLD=[x for x in OOS if x['i']>=TEST_START];R=np.array([x['residual'] for x in CAL]);BIAS=R.mean(axis=0);COV=np.cov(R.T);COV=.85*COV+.15*np.diag(np.diag(COV));DF=min(10,len(CAL)-1)
# Student-t residuals preserve score correlation; expanding-window calibration, not a formal exchangeability guarantee.
rng=np.random.default_rng(961114);noise=rng.multivariate_normal([0,0],COV,size=60000)*np.sqrt((DF-2)/rng.chisquare(DF,size=60000))[:,None]
# Calibrate spread on the independent chronological calibration subset. The holdout remains untouched.
cal_metrics=np.stack([abs((R-BIAS)[:,0]),abs((R-BIAS)[:,1]),abs((R-BIAS).sum(axis=1)),abs((R-BIAS)[:,0]-(R-BIAS)[:,1])],axis=1)
sim_metrics=np.stack([abs(noise[:,0]),abs(noise[:,1]),abs(noise.sum(axis=1)),abs(noise[:,0]-noise[:,1])],axis=1)
ratios=np.quantile(cal_metrics,.8,axis=0)/np.maximum(np.quantile(sim_metrics,.8,axis=0),1e-9);SCALE=float(max(.85,np.max(ratios)));noise*=SCALE
FINAL=Model(X,Y,ALPHA)
def predict_pair(g):
 xs=[design(g['homeId'],g['awayId'],True,g['anwurf_utc'],True),design(g['awayId'],g['homeId'],False,g['anwurf_utc'],True)]
 return np.array([FINAL.predict(xs[0]),FINAL.predict(xs[1])])+BIAS,xs
# Observed, opponent-adjusted team match residuals. The whole best/worst match stays coherent.
for t,events in EVENTS.items():
 for e in events:
  g=next(g for g in GAMES if g['spiel_id']==e['game']);pred,_=predict_pair(g);ix=0 if e['home'] else 1;e['residual']=np.array([e['gf']-pred[ix],e['ga']-pred[1-ix]])
 center=np.mean([e['residual'] for e in events],axis=0)
 for e in events:e['residual']-=center
TEAM_SCENARIOS={}
for t,events in EVENTS.items():
 n=len(events);shrink=n/(n+5);lo=min(events,key=lambda e:e['residual'][0]-e['residual'][1]);hi=max(events,key=lambda e:e['residual'][0]-e['residual'][1]);ss={}
 for mode,e in [('best',hi),('worst',lo)]:ss[mode]={'delta':(e['residual']*shrink).tolist(),'observedDelta':e['residual'].tolist(),'round':e['round'],'date':e['date'],'opponent':e['opponent'],'goalsFor':e['gf'],'goalsAgainst':e['ga'],'shrinkage':shrink}
 ss['average']={'delta':[0,0]};ss['games']=n;ss['meanFor']=CURRENT[t]['gf'];ss['meanAgainst']=CURRENT[t]['ga'];TEAM_SCENARIOS[t]=ss
# Descriptive within-team HPI sensitivity. No assertion that changing HPI causes a result change.
Z=[];target=[]
for t,events in EVENTS.items():
 fmean=mean([e['features']['hpiTop3'] for e in events],0);gmean=mean([e['features']['hpiKeeper'] for e in events],0)
 for e in events:
  f=e['features']['hpiTop3'];k=e['features']['hpiKeeper']
  if finite(f) and finite(k):Z.append([(f-fmean)/10,(k-gmean)/10]);target.append(e['residual'])
Z=np.array(Z);target=np.array(target);SLOPES=np.linalg.solve(Z.T@Z+np.eye(2)*20,Z.T@target)
print('HPI sensitivities',SLOPES.tolist(),flush=True)
STARS={}
for t in TIDS:
 roster=[]
 for (tid,pid),events in PLAYER_EVENTS.items():
  if tid!=t:continue
  valid=[e for e in events if finite(e['hpi'])]
  if len(valid)<3:continue
  avg=mean([e['hpi'] for e in valid]);best=max(valid,key=lambda e:e['hpi']);worst=min(valid,key=lambda e:e['hpi']);pos=ROSTER.get((t,pid),{}).get('position');role=1 if pos=='G' else 0
  # A single field player is one contributor to the top-three HPI feature; keepers share their role by playing-time share.
  if role==0:weight=1/3
  else:
   mytime=sum(sec(e['stats'].get('timeOnPlayingField')) if finite(sec(e['stats'].get('timeOnPlayingField'))) else 0 for e in valid)
   alltime=sum(sec(e['stats'].get('timeOnPlayingField')) if finite(sec(e['stats'].get('timeOnPlayingField'))) else 0 for es in PLAYER_EVENTS.values() for e in es if e['team']==t and e['position']=='G')
   weight=mytime/alltime if alltime else .5
  sh=len(valid)/(len(valid)+5);sc={}
  for mode,e in [('best',best),('worst',worst)]:sc[mode]={'delta':(SLOPES[role]*((e['hpi']-avg)/10)*weight*sh).tolist(),'hpi':e['hpi'],'round':e['round'],'date':e['date'],'opponent':e['opponent'],'goals':e['stats'].get('goalsScored'),'assists':e['stats'].get('assists')}
  sc['average']={'delta':[0,0],'hpi':avg};roster.append({'id':pid,'name':PEOPLE.get(pid,{}).get('name','Spieler'),'position':pos,'games':len(valid),'averageHpi':avg,'bestHpi':best['hpi'],'worstHpi':worst['hpi'],'averageGoals':mean([e['stats'].get('goalsScored') for e in events],0),'share':weight,'shrinkage':sh,'scenarios':sc})
 STARS[t]=sorted(roster,key=lambda s:s['averageHpi'],reverse=True)[:5]
UPCOMING=sorted([g for g in D['matches'] if g['status']=='SCHEDULED' and (not g['anwurf_utc'] or g['anwurf_utc']>CUTOFF)],key=lambda g:(g['anwurf_utc'] is None,g['anwurf_utc'] or '',g['spiel_id']))
FUTURE=[]
for g in UPCOMING:
 pred,xs=predict_pair(g);groups=[]
 for x in xs:
  group=collections.defaultdict(float)
  for (_,grp),v in zip(FEATURES,FINAL.contributions(x)):group[grp]+=float(v)
  groups.append(dict(group))
 samples=np.maximum(0,np.rint(pred+noise[:20000])).astype(int);margin=samples[:,0]-samples[:,1]
 probs=[float(np.mean(margin>0)),float(np.mean(margin==0)),float(np.mean(margin<0))]
 FUTURE.append({'id':g['spiel_id'],'home':g['homeId'],'away':g['awayId'],'date':g['anwurf_utc'],'round':g['spieltag'],'mean':pred.tolist(),'probabilities':probs,'contributions':groups,'intercept':FINAL.intercept,'bias':BIAS.tolist()})
# Independent held-out evaluation, frozen tuning and residual calibration.
validation=[]
for row in HOLD:
 g=GAMES[row['i']];pred=row['prediction']+BIAS;samples=np.maximum(0,np.rint(pred+noise)).astype(int);mar=samples[:,0]-samples[:,1];total=samples.sum(axis=1);probs=np.array([np.mean(mar>0),np.mean(mar==0),np.mean(mar<0)]);act=row['actual'];am=act[0]-act[1];truth=0 if am>0 else 1 if am==0 else 2;interval={}
 for level in [.8,.9,.95]:
  a=(1-level)/2;lo,hi=np.quantile(samples,[a,1-a],axis=0);ml,mh=np.quantile(mar,[a,1-a]);tl,th=np.quantile(total,[a,1-a]);interval[str(int(level*100))]={'home':[int(lo[0]),int(hi[0])],'away':[int(lo[1]),int(hi[1])],'margin':[int(ml),int(mh)],'total':[int(tl),int(th)],'coveredScore':bool(lo[0]<=act[0]<=hi[0] and lo[1]<=act[1]<=hi[1]),'coveredMargin':bool(ml<=am<=mh),'coveredTotal':bool(tl<=sum(act)<=th)}
 # Baseline uses exclusively earlier results.
 prev=[x for x in GAMES if x['anwurf_utc']<g['anwurf_utc']];baseline=[mean([x['heimtore'] for x in prev]),mean([x['auswaertstore'] for x in prev])]
 validation.append({'id':g['spiel_id'],'date':g['anwurf_utc'],'home':g['homeId'],'away':g['awayId'],'actual':act.tolist(),'prediction':pred.tolist(),'probabilities':probs.tolist(),'brier':float(np.sum((probs-np.eye(3)[truth])**2)),'correct':int(np.argmax(probs))==truth,'intervals':interval,'trainGames':row['trainGames'],'baseline':baseline})
mae=lambda k:float(np.mean([abs((v['actual'][0]-v['actual'][1])-(v[k][0]-v[k][1])) for v in validation]))
score_mae=lambda k:float(np.mean([abs(np.array(v['actual'])-np.array(v[k])) for v in validation]))
coverage={str(l):{'margin':mean([int(v['intervals'][str(l)]['coveredMargin']) for v in validation]),'total':mean([int(v['intervals'][str(l)]['coveredTotal']) for v in validation]),'jointScore':mean([int(v['intervals'][str(l)]['coveredScore']) for v in validation])} for l in [80,90,95]}
registry=[]
for k,md in METRICS.items():
 idxs=[i for i,(label,_) in enumerate(FEATURES) if label in ('own:'+k,'opp:'+k)];active=bool(any(FINAL.active[i] for i in idxs)) and ALPHA!=0
 if k=='games':reason='Historische Anzahl Spiele als Stichprobengröße und Glättung verwendet.';active=True
 elif k=='handballPerformanceIndex':reason='Andere Rohskala; stattdessen normalisierter HPI mit historischen Spieltagswerten verwendet.'
 elif k=='timePlayedPerMatch':reason='Quelle liefert unplausible konstante Nullen; Spielzeit aus ISO-Dauer verwendet.'
 else:reason='Historischer Teamwert bzw. Rollenaggregat, standardisiert und regularisiert.' if active else 'Kein nutzbarer variierender Historienwert oder Statistikmodell im Tuning nicht ausgewählt.'
 registry.append({'metric':k,'label':md['label'],'active':active,'reason':reason})
out={'runtime':{'teams':TIDS,'features':FEATURES,'profileKeys':PROFILE_KEYS,'keys':KEYS,'mu':FINAL.mu.tolist(),'center':FINAL.center.tolist(),'scale':FINAL.scale.tolist(),'beta':FINAL.beta.tolist(),'intercept':FINAL.intercept,'trainedAt':CUTOFF},'version':'2026-11-14-ridge-v1','cutoff':CUTOFF,'finishedGames':len(GAMES),'featureCount':P,'activeFeatures':int(FINAL.active.sum()),'regularization':ALPHA,'candidates':candidates,'selectionMetric':'Tordifferenz-MAE der Vollstatistik-Modelle auf den 18 zeitlich ersten OOS-Spielen. Das Ergebnis-/Ratingmodell ist eine separat ausgewiesene Referenz.','warmupGames':WARM,'tuningGames':TUNE,'calibrationGames':len(CAL),'testGames':len(HOLD),'df':DF,'covariance':(COV*SCALE*SCALE).tolist(),'bias':BIAS.tolist(),'calibrationScale':SCALE,'teamScenarios':TEAM_SCENARIOS,'stars':STARS,'hpiSensitivity':SLOPES.tolist(),'featureRegistry':registry,'fixtures':FUTURE,'validation':validation,'evaluation':{'scoreMAE':score_mae('prediction'),'marginMAE':mae('prediction'),'baselineScoreMAE':score_mae('baseline'),'baselineMarginMAE':mae('baseline'),'winnerAccuracy':mean([int(v['correct']) for v in validation]),'brier':mean([v['brier'] for v in validation]),'coverage':coverage},'noiseSamples':noise[:25000].round(5).tolist(),'residuals':R.tolist(),'notes':['Nur bestätigte Ergebnisse trainieren das Modell. Laufende und offene Spiele ausgeschlossen.','Bei jedem Rücktest ausschließlich frühere Anwurfzeiten; gleichzeitige Spiele ausgeschlossen.','Tuning, Streuungskalibrierung und 20 spätere Testspiele getrennt.','Historische Kennzahlen aus dem eingefrorenen Snapshot rekonstruiert, keine damals archivierten Datenstände.','Best/Worst: zusammenhängende gegnerbereinigte Spielleistungen, keine Kombination unabhängiger Einzelrekorde.','Schlüsselspieler-Szenarien beschreiben statistische HPI-Zusammenhänge, keine kausalen Spielereffekte.','Team- und Spielerszenarien nicht addiert; Verletzungen, Aufstellungen und Transfers nach dem Snapshot fehlen.','Szenario-Stabilität ist kein statistisches Konfidenzniveau. Intervalle sind empirisch kalibrierte Prognosebereiche ohne garantierte Abdeckung.','Tracking-Toplisten ausgeschlossen: unvollständige Auswahl, keine vergleichbare Vollhistorie.','Keine Live-Quoten. Faire Quoten aus dem Modell ohne Buchmachermarge. Keine Gewinngarantie.']}
def clean(v):
 if isinstance(v,dict):return {k:clean(x) for k,x in v.items()}
 if isinstance(v,list):return [clean(x) for x in v]
 if isinstance(v,np.generic):return v.item()
 if isinstance(v,float) and not math.isfinite(v):return None
 return v
out=clean(out);(ROOT/'predictions.json').write_text(json.dumps(out,ensure_ascii=False,separators=(',',':')),encoding='utf-8');print(json.dumps({'evaluation':out['evaluation'],'upcoming':len(FUTURE),'active':out['activeFeatures'],'cal':len(CAL),'test':len(HOLD),'alpha':ALPHA},indent=2),flush=True)
