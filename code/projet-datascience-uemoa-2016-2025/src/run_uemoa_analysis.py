import csv, os, math, json, statistics, shutil, zipfile, warnings
from collections import defaultdict, Counter
from datetime import datetime

import numpy as np
from scipy import stats
import matplotlib.pyplot as plt
import statsmodels.api as sm
from statsmodels.stats.outliers_influence import variance_inflation_factor
from statsmodels.stats.diagnostic import het_breuschpagan, linear_reset
from statsmodels.stats.stattools import durbin_watson, jarque_bera

from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge, ElasticNet, LinearRegression
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor, ExtraTreesRegressor, IsolationForest
from sklearn.dummy import DummyRegressor
from sklearn.model_selection import LeaveOneGroupOut
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score, silhouette_score
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.inspection import permutation_importance

warnings.filterwarnings('ignore')

BASE='/mnt/data'
OUT=os.path.join(BASE,'uemoa_analysis_output')
FIG=os.path.join(OUT,'figures')
TAB=os.path.join(OUT,'tables')
os.makedirs(FIG,exist_ok=True)
os.makedirs(TAB,exist_ok=True)

MODEL_CSV=os.path.join(BASE,'Base_Modele_UEMOA_2016_2025_COLLECTE_V2.csv')
PANEL_CSV=os.path.join(BASE,'Panel_Macro_UEMOA_2016_2025_COLLECTE_V1.csv')
EMISSIONS_CSV=os.path.join(BASE,'Emissions_Q4_UMOA_2016_2025_PARSEES.csv')
YIELDS_CSV=os.path.join(BASE,'Rendements_Q4_UMOA_2016_2025.csv')


def load_csv(path):
    with open(path,encoding='utf-8-sig',newline='') as f:
        reader=csv.DictReader(f)
        return reader.fieldnames,list(reader)

def fnum(x):
    if x is None: return np.nan
    s=str(x).strip()
    if not s: return np.nan
    try: return float(s.replace(',','.'))
    except Exception: return np.nan

def write_csv(path, headers, rows):
    with open(path,'w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(headers)
        w.writerows(rows)

def safe_round(x,n=4):
    if x is None or (isinstance(x,float) and (math.isnan(x) or math.isinf(x))): return ''
    return round(float(x),n)

# ---------------- Load ----------------
model_fields, model_rows_raw=load_csv(MODEL_CSV)
records=[]
for r in model_rows_raw:
    d={'country':r['country'],'iso3':r['iso3'],'year':int(r['year'])}
    for k in model_fields:
        if k not in ('country','iso3','year'):
            d[k]=fnum(r[k])
    records.append(d)

target_records=[r for r in records if not np.isnan(r['sovereign_spread'])]
country_levels=sorted({r['iso3'] for r in records})
country_names={r['iso3']:r['country'] for r in records}

panel_fields,panel_rows_raw=load_csv(PANEL_CSV)
panel_records=[]
for r in panel_rows_raw:
    d={'country':r['country'],'iso3':r['iso3'],'year':int(r['year']),'data_status':r.get('data_status','')}
    for k in panel_fields:
        if k not in ('country','iso3','year','data_status','source_primary','source_secondary','source_url','consultation_date','quality_comment'):
            d[k]=fnum(r.get(k,''))
    panel_records.append(d)

em_fields,em_rows=load_csv(EMISSIONS_CSV)
yield_fields,yield_rows=load_csv(YIELDS_CSV)

# ---------------- Data quality ----------------
quality_rows=[]
for field in model_fields:
    vals=[r.get(field,'') for r in model_rows_raw]
    non=sum(1 for v in vals if str(v).strip()!='')
    missing=len(vals)-non
    quality_rows.append([field,len(vals),non,missing,non/len(vals)])
quality_rows.sort(key=lambda x:x[4])
write_csv(os.path.join(TAB,'qualite_completude.csv'),['variable','observations_attendues','disponibles','manquantes','taux_completude'],quality_rows)

# Figure 1: missingness
plot_vars=[r[0] for r in quality_rows if r[0] not in ('country','iso3')]
missing_pct=[100*(1-r[4]) for r in quality_rows if r[0] not in ('country','iso3')]
plt.figure(figsize=(10,8))
plt.barh(plot_vars,missing_pct)
plt.xlabel('Données manquantes (%)')
plt.title('Complétude des variables de la base de modélisation')
plt.tight_layout()
plt.savefig(os.path.join(FIG,'01_completude_variables.png'),dpi=180)
plt.close()

# ---------------- Descriptive statistics ----------------
desc_vars=['sovereign_spread','q4_weighted_yield','q4_weighted_maturity_years','q4_coverage_ratio',
           'public_debt_gdp','budget_balance_gdp','primary_balance_gdp','inflation','real_gdp_growth',
           'current_account_gdp','interest_revenue','political_stability','government_effectiveness','corruption_control']
desc_rows=[]
for var in desc_vars:
    vals=np.array([r[var] for r in records if not np.isnan(r[var])],float)
    desc_rows.append([var,len(vals),np.mean(vals),np.std(vals,ddof=1) if len(vals)>1 else np.nan,np.min(vals),np.percentile(vals,25),np.median(vals),np.percentile(vals,75),np.max(vals)])
write_csv(os.path.join(TAB,'statistiques_descriptives.csv'),['variable','n','moyenne','ecart_type','minimum','q1','mediane','q3','maximum'],[[x[0],x[1]]+[safe_round(v) for v in x[2:]] for x in desc_rows])

# Country/year summaries
by_country=defaultdict(list); by_year=defaultdict(list)
for r in target_records:
    by_country[r['iso3']].append(r['sovereign_spread'])
    by_year[r['year']].append(r['sovereign_spread'])
country_spread_rows=[]
for iso in country_levels:
    vals=by_country.get(iso,[])
    country_spread_rows.append([country_names[iso],iso,len(vals),np.mean(vals) if vals else np.nan,np.std(vals,ddof=1) if len(vals)>1 else np.nan,np.min(vals) if vals else np.nan,np.max(vals) if vals else np.nan])
country_spread_rows.sort(key=lambda x:x[3])
write_csv(os.path.join(TAB,'spread_par_pays.csv'),['pays','iso3','n','spread_moyen','ecart_type','minimum','maximum'],[[x[0],x[1],x[2]]+[safe_round(v) for v in x[3:]] for x in country_spread_rows])
year_spread_rows=[[yr,len(vals),np.mean(vals),np.std(vals,ddof=1) if len(vals)>1 else np.nan] for yr,vals in sorted(by_year.items())]
write_csv(os.path.join(TAB,'spread_par_annee.csv'),['annee','n','spread_moyen','ecart_type'],[[x[0],x[1],safe_round(x[2]),safe_round(x[3])] for x in year_spread_rows])

# Figure 2: time trends
plt.figure(figsize=(11,6))
for iso in country_levels:
    rr=sorted([r for r in target_records if r['iso3']==iso],key=lambda x:x['year'])
    plt.plot([r['year'] for r in rr],[r['sovereign_spread'] for r in rr],marker='o',label=iso)
plt.xlabel('Année'); plt.ylabel('Spread souverain (points de %)')
plt.title('Évolution du spread souverain par pays')
plt.legend(ncol=4)
plt.tight_layout(); plt.savefig(os.path.join(FIG,'02_spread_tendance_pays.png'),dpi=180); plt.close()

# Figure 3: country averages
plt.figure(figsize=(9,5))
plt.bar([x[1] for x in country_spread_rows],[x[3] for x in country_spread_rows])
plt.ylabel('Spread moyen (points de %)')
plt.title('Spread souverain moyen par pays')
plt.tight_layout(); plt.savefig(os.path.join(FIG,'03_spread_moyen_pays.png'),dpi=180); plt.close()

# ---------------- Correlations ----------------
corr_vars=['sovereign_spread','public_debt_gdp','budget_balance_gdp','primary_balance_gdp','inflation','real_gdp_growth','current_account_gdp','interest_revenue','q4_weighted_maturity_years','q4_coverage_ratio']
# Pairwise correlations
corr_mat=np.full((len(corr_vars),len(corr_vars)),np.nan)
spear_mat=np.full_like(corr_mat,np.nan)
for i,a in enumerate(corr_vars):
    for j,b in enumerate(corr_vars):
        pairs=[(r[a],r[b]) for r in records if not np.isnan(r[a]) and not np.isnan(r[b])]
        if len(pairs)>=3:
            aa=np.array([p[0] for p in pairs]); bb=np.array([p[1] for p in pairs])
            corr_mat[i,j]=np.corrcoef(aa,bb)[0,1]
            spear_mat[i,j]=stats.spearmanr(aa,bb).statistic
write_csv(os.path.join(TAB,'correlation_pearson.csv'),['variable']+corr_vars,[[corr_vars[i]]+[safe_round(x) for x in corr_mat[i]] for i in range(len(corr_vars))])
write_csv(os.path.join(TAB,'correlation_spearman.csv'),['variable']+corr_vars,[[corr_vars[i]]+[safe_round(x) for x in spear_mat[i]] for i in range(len(corr_vars))])

plt.figure(figsize=(9,8))
im=plt.imshow(corr_mat,vmin=-1,vmax=1,aspect='auto')
plt.colorbar(im,label='Corrélation de Pearson')
plt.xticks(range(len(corr_vars)),corr_vars,rotation=75,ha='right')
plt.yticks(range(len(corr_vars)),corr_vars)
plt.title('Matrice de corrélation - variables principales')
plt.tight_layout(); plt.savefig(os.path.join(FIG,'04_matrice_correlation.png'),dpi=180); plt.close()

# Figure 5: coverage vs spread
plt.figure(figsize=(8,6))
for iso in country_levels:
    rr=[r for r in target_records if r['iso3']==iso]
    plt.scatter([r['q4_coverage_ratio'] for r in rr],[r['sovereign_spread'] for r in rr],label=iso)
plt.xlabel('Taux de couverture T4'); plt.ylabel('Spread souverain')
plt.title('Relation entre demande des investisseurs et prime de risque')
plt.legend(ncol=4)
plt.tight_layout(); plt.savefig(os.path.join(FIG,'05_spread_vs_couverture.png'),dpi=180); plt.close()

# ---------------- Group comparisons ----------------
group_test_rows=[]
for dummy,label in [('covid_dummy','COVID'),('global_tightening_dummy','Durcissement monétaire mondial'),('coup_dummy',"Coup d'État")]:
    a=np.array([r['sovereign_spread'] for r in target_records if r[dummy]==1],float)
    b=np.array([r['sovereign_spread'] for r in target_records if r[dummy]==0],float)
    if len(a)>=2 and len(b)>=2:
        t=stats.ttest_ind(a,b,equal_var=False)
        mw=stats.mannwhitneyu(a,b,alternative='two-sided')
        group_test_rows.append([label,len(a),np.mean(a),len(b),np.mean(b),np.mean(a)-np.mean(b),t.statistic,t.pvalue,mw.statistic,mw.pvalue])
write_csv(os.path.join(TAB,'tests_groupes.csv'),['groupe','n_1','moyenne_1','n_0','moyenne_0','difference','t_stat','t_pvalue','mannwhitney_stat','mannwhitney_pvalue'],[[x[0],x[1],safe_round(x[2]),x[3],safe_round(x[4])]+[safe_round(v) for v in x[5:]] for x in group_test_rows])

# ---------------- Econometrics ----------------
core_features=['public_debt_gdp','budget_balance_gdp','inflation','real_gdp_growth','current_account_gdp','interest_revenue','q4_weighted_maturity_years','q4_coverage_ratio']
complete=[r for r in target_records if all(not np.isnan(r[f]) for f in core_features)]
X_core=np.array([[r[f] for f in core_features] for r in complete],float)
y_core=np.array([r['sovereign_spread'] for r in complete],float)
X_const=sm.add_constant(X_core)
ols_plain=sm.OLS(y_core,X_const).fit()
ols_hc3=sm.OLS(y_core,X_const).fit(cov_type='HC3')

ols_rows=[]
for i,name in enumerate(['constante']+core_features):
    ols_rows.append([name,ols_hc3.params[i],ols_hc3.bse[i],ols_hc3.tvalues[i],ols_hc3.pvalues[i],ols_hc3.conf_int()[i,0],ols_hc3.conf_int()[i,1]])
write_csv(os.path.join(TAB,'modele_ols_hc3.csv'),['variable','coefficient','erreur_standard','statistique','p_value','ic95_bas','ic95_haut'],[[x[0]]+[safe_round(v,6) for v in x[1:]] for x in ols_rows])

# FE country + year dummies
countries_sorted=sorted({r['iso3'] for r in complete}); years_sorted=sorted({r['year'] for r in complete})
X_fe=[list(r[f] for f in core_features) for r in complete]
fe_names=core_features.copy()
for c in countries_sorted[1:]:
    fe_names.append('country_'+c)
    for row,r in zip(X_fe,complete): row.append(1.0 if r['iso3']==c else 0.0)
for yr in years_sorted[1:]:
    fe_names.append('year_'+str(yr))
    for row,r in zip(X_fe,complete): row.append(1.0 if r['year']==yr else 0.0)
groups=np.array([r['iso3'] for r in complete])
fe=sm.OLS(y_core,sm.add_constant(np.array(X_fe,float))).fit(cov_type='cluster',cov_kwds={'groups':groups,'use_correction':True})
fe_rows=[]
for i,name in enumerate(['constante']+fe_names):
    fe_rows.append([name,fe.params[i],fe.bse[i],fe.tvalues[i],fe.pvalues[i],fe.conf_int()[i,0],fe.conf_int()[i,1]])
write_csv(os.path.join(TAB,'modele_effets_fixes.csv'),['variable','coefficient','erreur_standard','statistique','p_value','ic95_bas','ic95_haut'],[[x[0]]+[safe_round(v,6) for v in x[1:]] for x in fe_rows])

# Random intercept mixed model
mixed=sm.MixedLM(y_core,X_const,groups=groups).fit(reml=False,method='lbfgs',maxiter=500,disp=False)
mixed_rows=[]
for i,name in enumerate(['constante']+core_features):
    mixed_rows.append([name,mixed.params[i],mixed.bse[i],mixed.tvalues[i],mixed.pvalues[i]])
write_csv(os.path.join(TAB,'modele_effets_aleatoires_approx.csv'),['variable','coefficient','erreur_standard','statistique','p_value'],[[x[0]]+[safe_round(v,6) for v in x[1:]] for x in mixed_rows])

# Diagnostics
bp=het_breuschpagan(ols_plain.resid,X_const)
reset=linear_reset(ols_plain,power=2,use_f=True)
jb=jarque_bera(ols_plain.resid)
diagnostics=[
['R2_OLS',ols_plain.rsquared],['R2_ajuste_OLS',ols_plain.rsquared_adj],['AIC_OLS',ols_plain.aic],['BIC_OLS',ols_plain.bic],
['Breusch_Pagan_LM',bp[0]],['Breusch_Pagan_p',bp[1]],['Breusch_Pagan_F',bp[2]],['Breusch_Pagan_F_p',bp[3]],
['Durbin_Watson',durbin_watson(ols_plain.resid)],['Jarque_Bera',jb[0]],['Jarque_Bera_p',jb[1]],
['RESET_F',reset.fvalue],['RESET_p',reset.pvalue],['R2_FE',fe.rsquared],['R2_ajuste_FE',fe.rsquared_adj],
['AIC_MixedLM',mixed.aic],['LogLik_MixedLM',mixed.llf]
]
write_csv(os.path.join(TAB,'diagnostics_modeles.csv'),['indicateur','valeur'],[[x[0],safe_round(x[1],6)] for x in diagnostics])

vif_rows=[]
for i,name in enumerate(core_features):
    vif_rows.append([name,variance_inflation_factor(X_core,i)])
write_csv(os.path.join(TAB,'vif_multicollinearite.csv'),['variable','vif'],[[x[0],safe_round(x[1],4)] for x in vif_rows])

# ---------------- Machine learning ----------------
ml_features=['public_debt_gdp','budget_balance_gdp','inflation','real_gdp_growth','current_account_gdp','interest_revenue','policy_rate_bceao','political_stability','government_effectiveness','corruption_control','coup_dummy','covid_dummy','global_tightening_dummy','q4_weighted_maturity_years','q4_coverage_ratio','year']
X=[]
for r in target_records:
    vals=[r[f] if f!='year' else float(r['year']) for f in ml_features]
    vals += [1.0 if r['iso3']==c else 0.0 for c in country_levels[1:]]
    X.append(vals)
X=np.array(X,float); y=np.array([r['sovereign_spread'] for r in target_records],float)
groups_ml=np.array([r['iso3'] for r in target_records]); years=np.array([r['year'] for r in target_records])
feature_names=ml_features+['country_'+c for c in country_levels[1:]]
models={
'Baseline moyenne':Pipeline([('imp',SimpleImputer(strategy='median')),('model',DummyRegressor(strategy='mean'))]),
'Régression linéaire':Pipeline([('imp',SimpleImputer(strategy='median')),('scale',StandardScaler()),('model',LinearRegression())]),
'Ridge':Pipeline([('imp',SimpleImputer(strategy='median')),('scale',StandardScaler()),('model',Ridge(alpha=10.0))]),
'ElasticNet':Pipeline([('imp',SimpleImputer(strategy='median')),('scale',StandardScaler()),('model',ElasticNet(alpha=0.1,l1_ratio=0.5,max_iter=10000,random_state=42))]),
'Random Forest':Pipeline([('imp',SimpleImputer(strategy='median')),('model',RandomForestRegressor(n_estimators=500,max_depth=4,min_samples_leaf=3,max_features=0.7,random_state=42))]),
'Gradient Boosting':Pipeline([('imp',SimpleImputer(strategy='median')),('model',GradientBoostingRegressor(n_estimators=200,learning_rate=0.03,max_depth=2,min_samples_leaf=3,random_state=42))]),
'Extra Trees':Pipeline([('imp',SimpleImputer(strategy='median')),('model',ExtraTreesRegressor(n_estimators=500,max_depth=4,min_samples_leaf=2,max_features=0.8,random_state=42))])
}
logo=LeaveOneGroupOut(); ml_rows=[]; predictions={}
for name,model in models.items():
    pred=np.full(len(y),np.nan)
    for tr,te in logo.split(X,y,groups_ml):
        model.fit(X[tr],y[tr]); pred[te]=model.predict(X[te])
    ml_rows.append([name,'Leave-one-country-out',len(y),mean_absolute_error(y,pred),math.sqrt(mean_squared_error(y,pred)),r2_score(y,pred)])
    predictions[(name,'LOCO')]=pred
train=years<=2022; test=years>=2023
for name,model in models.items():
    model.fit(X[train],y[train]); pred=model.predict(X[test])
    ml_rows.append([name,'Validation temporelle 2023-2025',int(test.sum()),mean_absolute_error(y[test],pred),math.sqrt(mean_squared_error(y[test],pred)),r2_score(y[test],pred)])
    predictions[(name,'TIME')]=pred
write_csv(os.path.join(TAB,'performance_modeles_ml.csv'),['modele','validation','n_test','mae','rmse','r2'],[[x[0],x[1],x[2],safe_round(x[3]),safe_round(x[4]),safe_round(x[5])] for x in ml_rows])

# Macro vs macro+market Ridge
base_features=['public_debt_gdp','budget_balance_gdp','inflation','real_gdp_growth','current_account_gdp','interest_revenue','policy_rate_bceao','political_stability','government_effectiveness','corruption_control','coup_dummy','covid_dummy','global_tightening_dummy','year']
ablation_rows=[]
for label,features in [('Macro seulement',base_features),('Macro + marché',ml_features)]:
    XX=[]
    for r in target_records:
        vals=[r[f] if f!='year' else float(r['year']) for f in features]
        vals += [1.0 if r['iso3']==c else 0.0 for c in country_levels[1:]]
        XX.append(vals)
    XX=np.array(XX,float); pred=np.full(len(y),np.nan)
    m=Pipeline([('imp',SimpleImputer(strategy='median')),('scale',StandardScaler()),('model',Ridge(alpha=10.0))])
    for tr,te in logo.split(XX,y,groups_ml):
        m.fit(XX[tr],y[tr]); pred[te]=m.predict(XX[te])
    ablation_rows.append([label,mean_absolute_error(y,pred),math.sqrt(mean_squared_error(y,pred)),r2_score(y,pred)])
write_csv(os.path.join(TAB,'ablation_macro_marche.csv'),['jeu_variables','mae','rmse','r2'],[[x[0]]+[safe_round(v) for v in x[1:]] for x in ablation_rows])

# Figure 6 ML performance LOCO
loco_rows=[r for r in ml_rows if r[1]=='Leave-one-country-out']
plt.figure(figsize=(9,5))
plt.bar([r[0] for r in loco_rows],[r[4] for r in loco_rows])
plt.ylabel('RMSE - validation par pays')
plt.title('Comparaison des modèles prédictifs')
plt.xticks(rotation=35,ha='right')
plt.tight_layout(); plt.savefig(os.path.join(FIG,'06_performance_modeles_ml.png'),dpi=180); plt.close()

# Figure 7 actual vs predicted ridge LOCO
ridge_pred=predictions[('Ridge','LOCO')]
plt.figure(figsize=(6,6))
plt.scatter(y,ridge_pred)
lo=min(np.min(y),np.min(ridge_pred)); hi=max(np.max(y),np.max(ridge_pred))
plt.plot([lo,hi],[lo,hi])
plt.xlabel('Spread observé'); plt.ylabel('Spread prédit')
plt.title('Ridge - validation Leave-One-Country-Out')
plt.tight_layout(); plt.savefig(os.path.join(FIG,'07_observe_vs_predit_ridge.png'),dpi=180); plt.close()

# Ridge standardized coefficients
ridge=models['Ridge']; ridge.fit(X,y)
coef=ridge.named_steps['model'].coef_
coef_rows=sorted([[feature_names[i],coef[i],abs(coef[i])] for i in range(len(feature_names))],key=lambda x:x[2],reverse=True)
write_csv(os.path.join(TAB,'importance_ridge.csv'),['variable','coefficient_standardise','importance_absolue'],[[x[0],safe_round(x[1],6),safe_round(x[2],6)] for x in coef_rows])
plt.figure(figsize=(9,7))
top=coef_rows[:15][::-1]
plt.barh([x[0] for x in top],[x[1] for x in top])
plt.xlabel('Coefficient standardisé Ridge')
plt.title('Principaux déterminants prédictifs du spread')
plt.tight_layout(); plt.savefig(os.path.join(FIG,'08_importance_ridge.png'),dpi=180); plt.close()

# ---------------- Clustering and PCA ----------------
cluster_features=['sovereign_spread','public_debt_gdp','budget_balance_gdp','inflation','real_gdp_growth','current_account_gdp','interest_revenue','political_stability','government_effectiveness','corruption_control','q4_weighted_maturity_years','q4_coverage_ratio']
country_rows=[]
for iso in country_levels:
    rr=[r for r in target_records if r['iso3']==iso and r['year']>=2020]
    vals=[]
    for f in cluster_features:
        a=[r[f] for r in rr if not np.isnan(r[f])]
        vals.append(np.mean(a) if a else np.nan)
    country_rows.append([iso,country_names[iso],vals])
Xc=np.array([x[2] for x in country_rows],float)
Xci=SimpleImputer(strategy='median').fit_transform(Xc); Xcs=StandardScaler().fit_transform(Xci)
sil=[]
for k in range(2,5):
    lab=KMeans(n_clusters=k,n_init=100,random_state=42).fit_predict(Xcs)
    sil.append([k,silhouette_score(Xcs,lab)])
write_csv(os.path.join(TAB,'silhouette_clustering.csv'),['k','score_silhouette'],[[k,safe_round(s)] for k,s in sil])
km=KMeans(n_clusters=3,n_init=100,random_state=42).fit(Xcs)
pca=PCA(n_components=2,random_state=42).fit(Xcs); pcs=pca.transform(Xcs)
cluster_out=[]
for i,row in enumerate(country_rows):
    cluster_out.append([row[1],row[0],int(km.labels_[i])+1,pcs[i,0],pcs[i,1]])
write_csv(os.path.join(TAB,'clusters_pays.csv'),['pays','iso3','cluster','pca1','pca2'],[[x[0],x[1],x[2],safe_round(x[3]),safe_round(x[4])] for x in cluster_out])
plt.figure(figsize=(8,6))
for x in cluster_out:
    plt.scatter(x[3],x[4],label=x[1])
    plt.text(x[3],x[4],x[1])
plt.xlabel(f'PCA 1 ({pca.explained_variance_ratio_[0]*100:.1f} %)')
plt.ylabel(f'PCA 2 ({pca.explained_variance_ratio_[1]*100:.1f} %)')
plt.title('Cartographie des profils souverains - PCA')
plt.tight_layout(); plt.savefig(os.path.join(FIG,'09_pca_clusters_pays.png'),dpi=180); plt.close()

# ---------------- Anomalies ----------------
anom_features=['sovereign_spread','public_debt_gdp','budget_balance_gdp','inflation','real_gdp_growth','current_account_gdp','interest_revenue','q4_weighted_maturity_years','q4_coverage_ratio']
Xa=np.array([[r[f] for f in anom_features] for r in target_records],float)
Xas=StandardScaler().fit_transform(SimpleImputer(strategy='median').fit_transform(Xa))
iso_model=IsolationForest(n_estimators=500,contamination=0.1,random_state=42).fit(Xas)
scores=-iso_model.score_samples(Xas); labels=iso_model.predict(Xas)
anom_rows=[]
for i,r in enumerate(target_records):
    anom_rows.append([r['country'],r['iso3'],r['year'],r['sovereign_spread'],scores[i],1 if labels[i]==-1 else 0])
anom_rows.sort(key=lambda x:x[4],reverse=True)
write_csv(os.path.join(TAB,'anomalies_isolation_forest.csv'),['pays','iso3','annee','spread','score_anomalie','anomalie'],[[x[0],x[1],x[2],safe_round(x[3]),safe_round(x[4],6),x[5]] for x in anom_rows])

# ---------------- Efficiency index ----------------
eff_features=['sovereign_spread','q4_weighted_maturity_years','q4_coverage_ratio','interest_revenue','public_debt_gdp','real_gdp_growth','budget_balance_gdp']
directions=np.array([-1,1,1,-1,-1,1,1],float)
eff=[]
for iso in country_levels:
    rr=[r for r in target_records if r['iso3']==iso and r['year']>=2022]
    vals=[]
    for f in eff_features:
        a=[r[f] for r in rr if not np.isnan(r[f])]
        vals.append(np.mean(a) if a else np.nan)
    eff.append([iso,country_names[iso],vals])
Xe=np.array([x[2] for x in eff],float); Xe=SimpleImputer(strategy='median').fit_transform(Xe)
Ze=StandardScaler().fit_transform(Xe)*directions; score=Ze.mean(axis=1)
eff_rows=[]
for i,row in enumerate(eff): eff_rows.append([row[1],row[0],score[i]]+list(Xe[i]))
eff_rows.sort(key=lambda x:x[2],reverse=True)
write_csv(os.path.join(TAB,'indice_efficience_financement.csv'),['pays','iso3','score_efficience']+eff_features,[[x[0],x[1],safe_round(x[2],6)]+[safe_round(v) for v in x[3:]] for x in eff_rows])

# ---------------- Debt scenarios ----------------
scenario_rows=[]
for iso in country_levels:
    rr=sorted([r for r in panel_records if r['iso3']==iso],key=lambda x:x['year'])
    latest=[r for r in rr if r['year']==2025][0]
    recent=[r for r in rr if r['year']>=2023]
    avg_r=np.nanmean([r['effective_interest_rate'] for r in recent])
    avg_g=np.nanmean([r['real_gdp_growth'] for r in recent])
    avg_pb=np.nanmean([r['primary_balance_gdp'] for r in recent])
    d0=latest['public_debt_gdp']
    defs={'Favorable':(avg_r-1,avg_g+1.5,avg_pb+1),'Central':(avg_r,avg_g,avg_pb),'Défavorable':(avg_r+2,avg_g-2,avg_pb-2)}
    for scen,(rrate,growth,pb) in defs.items():
        d=d0
        for yr in range(2026,2031):
            d=((1+rrate/100)/(1+growth/100))*d-pb
            scenario_rows.append([country_names[iso],iso,scen,yr,d,rrate,growth,pb,d0,latest['data_status']])
write_csv(os.path.join(TAB,'scenarios_dette_2026_2030.csv'),['pays','iso3','scenario','annee','dette_pib','taux_interet','croissance','solde_primaire','dette_2025','statut_2025'],[[x[0],x[1],x[2],x[3],safe_round(x[4]),safe_round(x[5]),safe_round(x[6]),safe_round(x[7]),safe_round(x[8]),x[9]] for x in scenario_rows])

# 2030 comparison figure
plt.figure(figsize=(10,6))
central=[]; adverse=[]; labels=[]
for iso in country_levels:
    labels.append(iso)
    central.append(next(x[4] for x in scenario_rows if x[1]==iso and x[2]=='Central' and x[3]==2030))
    adverse.append(next(x[4] for x in scenario_rows if x[1]==iso and x[2]=='Défavorable' and x[3]==2030))
x=np.arange(len(labels)); width=0.36
plt.bar(x-width/2,central,width,label='Central')
plt.bar(x+width/2,adverse,width,label='Défavorable')
plt.xticks(x,labels); plt.ylabel('Dette publique / PIB en 2030 (%)')
plt.title('Scénarios de soutenabilité de la dette à horizon 2030')
plt.legend(); plt.tight_layout(); plt.savefig(os.path.join(FIG,'10_scenarios_dette_2030.png'),dpi=180); plt.close()

# ---------------- Summary JSON ----------------
summary={
'generated_at':datetime.now().isoformat(),
'n_panel':len(records),'n_target':len(target_records),'target_completeness':len(target_records)/len(records),
'n_emission_tranches':len(em_rows),'spread_mean':float(np.mean([r['sovereign_spread'] for r in target_records])),
'spread_median':float(np.median([r['sovereign_spread'] for r in target_records])),
'spread_min':float(np.min([r['sovereign_spread'] for r in target_records])),
'spread_max':float(np.max([r['sovereign_spread'] for r in target_records])),
'best_loco_model':min([r for r in ml_rows if r[1]=='Leave-one-country-out'],key=lambda x:x[4])[0],
'best_loco_rmse':min([r for r in ml_rows if r[1]=='Leave-one-country-out'],key=lambda x:x[4])[4],
'best_loco_r2':min([r for r in ml_rows if r[1]=='Leave-one-country-out'],key=lambda x:x[4])[5],
'best_time_model':min([r for r in ml_rows if r[1]=='Validation temporelle 2023-2025'],key=lambda x:x[4])[0],
'best_time_rmse':min([r for r in ml_rows if r[1]=='Validation temporelle 2023-2025'],key=lambda x:x[4])[4],
'ols_r2':float(ols_plain.rsquared),'ols_adj_r2':float(ols_plain.rsquared_adj),'fe_r2':float(fe.rsquared),'fe_adj_r2':float(fe.rsquared_adj),
'bp_pvalue':float(bp[1]),'reset_pvalue':float(reset.pvalue),'jarque_bera_pvalue':float(jb[1]),'durbin_watson':float(durbin_watson(ols_plain.resid)),
'pca_explained_2':float(pca.explained_variance_ratio_.sum()),
'country_spread_order':[x[1] for x in country_spread_rows],
'efficiency_ranking':[x[1] for x in eff_rows],
'anomaly_top':anom_rows[:10]
}
with open(os.path.join(OUT,'analysis_summary.json'),'w',encoding='utf-8') as f: json.dump(summary,f,ensure_ascii=False,indent=2)

print(json.dumps(summary,ensure_ascii=False,indent=2))
