import csv, os, math, json, warnings
from collections import defaultdict
from datetime import datetime
import numpy as np
import matplotlib.pyplot as plt
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.decomposition import PCA
from sklearn.ensemble import IsolationForest
warnings.filterwarnings('ignore')
BASE='/mnt/data'; OUT=os.path.join(BASE,'uemoa_analysis_output'); FIG=os.path.join(OUT,'figures'); TAB=os.path.join(OUT,'tables')
os.makedirs(FIG,exist_ok=True); os.makedirs(TAB,exist_ok=True)

def load_csv(path):
    with open(path,encoding='utf-8-sig',newline='') as f:
        r=csv.DictReader(f); return r.fieldnames,list(r)
def fnum(x):
    try:
        s=str(x).strip()
        return float(s.replace(',','.')) if s else np.nan
    except: return np.nan
def write_csv(path,h,rows):
    with open(path,'w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f); w.writerow(h); w.writerows(rows)
def sr(x,n=4):
    if x is None or (isinstance(x,float) and (np.isnan(x) or np.isinf(x))): return ''
    return round(float(x),n)

mf,mr=load_csv(os.path.join(BASE,'Base_Modele_UEMOA_2016_2025_COLLECTE_V2.csv'))
records=[]
for r in mr:
    d={'country':r['country'],'iso3':r['iso3'],'year':int(r['year'])}
    for k in mf:
        if k not in ('country','iso3','year'): d[k]=fnum(r[k])
    records.append(d)
target=[r for r in records if not np.isnan(r['sovereign_spread'])]
levels=sorted({r['iso3'] for r in records}); names={r['iso3']:r['country'] for r in records}
pf,pr=load_csv(os.path.join(BASE,'Panel_Macro_UEMOA_2016_2025_COLLECTE_V1.csv'))
panel=[]
for r in pr:
    d={'country':r['country'],'iso3':r['iso3'],'year':int(r['year']),'data_status':r.get('data_status','')}
    for k in pf:
        if k not in ('country','iso3','year','data_status','source_primary','source_secondary','source_url','consultation_date','quality_comment'): d[k]=fnum(r.get(k,''))
    panel.append(d)

# clustering
cluster_features=['sovereign_spread','public_debt_gdp','budget_balance_gdp','inflation','real_gdp_growth','current_account_gdp','interest_revenue','political_stability','government_effectiveness','corruption_control','q4_weighted_maturity_years','q4_coverage_ratio']
country_rows=[]
for iso in levels:
    rr=[r for r in target if r['iso3']==iso and r['year']>=2020]
    vals=[]
    for f in cluster_features:
        a=[r[f] for r in rr if not np.isnan(r[f])]; vals.append(np.mean(a) if a else np.nan)
    country_rows.append([iso,names[iso],vals])
Xc=np.array([x[2] for x in country_rows],float)
Xcs=StandardScaler().fit_transform(SimpleImputer(strategy='median').fit_transform(Xc))
sil=[]
for k in range(2,5):
    lab=KMeans(n_clusters=k,n_init=5,random_state=42).fit_predict(Xcs); sil.append([k,silhouette_score(Xcs,lab)])
write_csv(os.path.join(TAB,'silhouette_clustering.csv'),['k','score_silhouette'],[[k,sr(v)] for k,v in sil])
km=KMeans(n_clusters=3,n_init=5,random_state=42).fit(Xcs)
pca=PCA(n_components=2).fit(Xcs); pcs=pca.transform(Xcs)
clusters=[]
for i,row in enumerate(country_rows): clusters.append([row[1],row[0],int(km.labels_[i])+1,pcs[i,0],pcs[i,1]])
write_csv(os.path.join(TAB,'clusters_pays.csv'),['pays','iso3','cluster','pca1','pca2'],[[x[0],x[1],x[2],sr(x[3]),sr(x[4])] for x in clusters])
plt.figure(figsize=(8,6))
for x in clusters:
    plt.scatter(x[3],x[4]); plt.text(x[3],x[4],x[1])
plt.xlabel(f'PCA 1 ({pca.explained_variance_ratio_[0]*100:.1f} %)'); plt.ylabel(f'PCA 2 ({pca.explained_variance_ratio_[1]*100:.1f} %)')
plt.title('Cartographie des profils souverains - PCA'); plt.tight_layout(); plt.savefig(os.path.join(FIG,'09_pca_clusters_pays.png'),dpi=180); plt.close()

# anomalies
anom_features=['sovereign_spread','public_debt_gdp','budget_balance_gdp','inflation','real_gdp_growth','current_account_gdp','interest_revenue','q4_weighted_maturity_years','q4_coverage_ratio']
Xa=np.array([[r[f] for f in anom_features] for r in target],float)
Xas=StandardScaler().fit_transform(SimpleImputer(strategy='median').fit_transform(Xa))
iso=IsolationForest(n_estimators=80,contamination=0.1,random_state=42,n_jobs=1).fit(Xas)
scores=-iso.score_samples(Xas); labels=iso.predict(Xas)
anoms=[]
for i,r in enumerate(target): anoms.append([r['country'],r['iso3'],r['year'],r['sovereign_spread'],scores[i],1 if labels[i]==-1 else 0])
anoms.sort(key=lambda x:x[4],reverse=True)
write_csv(os.path.join(TAB,'anomalies_isolation_forest.csv'),['pays','iso3','annee','spread','score_anomalie','anomalie'],[[x[0],x[1],x[2],sr(x[3]),sr(x[4],6),x[5]] for x in anoms])

# efficiency
eff_features=['sovereign_spread','q4_weighted_maturity_years','q4_coverage_ratio','interest_revenue','public_debt_gdp','real_gdp_growth','budget_balance_gdp']
dirs=np.array([-1,1,1,-1,-1,1,1],float); eff=[]
for iso in levels:
    rr=[r for r in target if r['iso3']==iso and r['year']>=2022]; vals=[]
    for f in eff_features:
        a=[r[f] for r in rr if not np.isnan(r[f])]; vals.append(np.mean(a) if a else np.nan)
    eff.append([iso,names[iso],vals])
Xe=SimpleImputer(strategy='median').fit_transform(np.array([x[2] for x in eff],float))
score=(StandardScaler().fit_transform(Xe)*dirs).mean(axis=1)
eff_rows=[[eff[i][1],eff[i][0],score[i]]+list(Xe[i]) for i in range(len(eff))]
eff_rows.sort(key=lambda x:x[2],reverse=True)
write_csv(os.path.join(TAB,'indice_efficience_financement.csv'),['pays','iso3','score_efficience']+eff_features,[[x[0],x[1],sr(x[2],6)]+[sr(v) for v in x[3:]] for x in eff_rows])

# debt scenarios
scenario=[]
for iso in levels:
    rr=sorted([r for r in panel if r['iso3']==iso],key=lambda x:x['year']); latest=[r for r in rr if r['year']==2025][0]; recent=[r for r in rr if r['year']>=2023]
    ar=np.nanmean([r['effective_interest_rate'] for r in recent]); ag=np.nanmean([r['real_gdp_growth'] for r in recent]); ap=np.nanmean([r['primary_balance_gdp'] for r in recent]); d0=latest['public_debt_gdp']
    defs={'Favorable':(ar-1,ag+1.5,ap+1),'Central':(ar,ag,ap),'Défavorable':(ar+2,ag-2,ap-2)}
    for sc,(ri,gr,pb) in defs.items():
        d=d0
        for yr in range(2026,2031):
            d=((1+ri/100)/(1+gr/100))*d-pb
            scenario.append([names[iso],iso,sc,yr,d,ri,gr,pb,d0,latest['data_status']])
write_csv(os.path.join(TAB,'scenarios_dette_2026_2030.csv'),['pays','iso3','scenario','annee','dette_pib','taux_interet','croissance','solde_primaire','dette_2025','statut_2025'],[[x[0],x[1],x[2],x[3],sr(x[4]),sr(x[5]),sr(x[6]),sr(x[7]),sr(x[8]),x[9]] for x in scenario])
plt.figure(figsize=(10,6)); xx=np.arange(len(levels)); w=.36
central=[next(x[4] for x in scenario if x[1]==iso and x[2]=='Central' and x[3]==2030) for iso in levels]
adverse=[next(x[4] for x in scenario if x[1]==iso and x[2]=='Défavorable' and x[3]==2030) for iso in levels]
plt.bar(xx-w/2,central,w,label='Central'); plt.bar(xx+w/2,adverse,w,label='Défavorable'); plt.xticks(xx,levels)
plt.ylabel('Dette publique / PIB en 2030 (%)'); plt.title('Scénarios de soutenabilité de la dette à horizon 2030'); plt.legend(); plt.tight_layout(); plt.savefig(os.path.join(FIG,'10_scenarios_dette_2030.png'),dpi=180); plt.close()

# summary from saved tables
perf_f,perf=load_csv(os.path.join(TAB,'performance_modeles_ml.csv'))
loco=[r for r in perf if r['validation']=='Leave-one-country-out']; time=[r for r in perf if r['validation']=='Validation temporelle 2023-2025']
best_loco=min(loco,key=lambda r:float(r['rmse'])); best_time=min(time,key=lambda r:float(r['rmse']))
diag_f,diag=load_csv(os.path.join(TAB,'diagnostics_modeles.csv')); diagd={r['indicateur']:float(r['valeur']) for r in diag}
summary={
'generated_at':datetime.now().isoformat(),'n_panel':len(records),'n_target':len(target),'target_completeness':len(target)/len(records),
'n_emission_tranches':561,'spread_mean':float(np.mean([r['sovereign_spread'] for r in target])),'spread_median':float(np.median([r['sovereign_spread'] for r in target])),
'spread_min':float(np.min([r['sovereign_spread'] for r in target])),'spread_max':float(np.max([r['sovereign_spread'] for r in target])),
'best_loco_model':best_loco['modele'],'best_loco_rmse':float(best_loco['rmse']),'best_loco_r2':float(best_loco['r2']),
'best_time_model':best_time['modele'],'best_time_rmse':float(best_time['rmse']),'best_time_r2':float(best_time['r2']),
'ols_r2':diagd['R2_OLS'],'ols_adj_r2':diagd['R2_ajuste_OLS'],'fe_r2':diagd['R2_FE'],'fe_adj_r2':diagd['R2_ajuste_FE'],
'bp_pvalue':diagd['Breusch_Pagan_p'],'reset_pvalue':diagd['RESET_p'],'jarque_bera_pvalue':diagd['Jarque_Bera_p'],'durbin_watson':diagd['Durbin_Watson'],
'pca_explained_2':float(pca.explained_variance_ratio_.sum()),'efficiency_ranking':[x[1] for x in eff_rows],'anomaly_top':anoms[:10]
}
with open(os.path.join(OUT,'analysis_summary.json'),'w',encoding='utf-8') as f: json.dump(summary,f,ensure_ascii=False,indent=2)
print(json.dumps(summary,ensure_ascii=False,indent=2))
