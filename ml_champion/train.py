# %%
import mlflow
import pandas as pd
import matplotlib.pyplot as plt
from sklearn import model_selection
from feature_engine import imputation
from sklearn import ensemble
from sklearn import metrics
from sklearn import pipeline
import dotenv
import os
dotenv.load_dotenv()

# %%
mlflow.set_tracking_uri(os.getenv("MLFLOW_URI"))
mlflow.set_experiment(experiment_id=1)
# %%
df = pd.read_csv('../data/abt_f1_drivers_champion.csv', sep=';')
# %%
df['year'] = df['dtref'].apply(lambda x: x.split('-')[0]).astype(int)

df_oot = df[df['year'] == 2025].copy()

df_analytics = df[df['year'] < 2025].copy()

# %%
df_year_round = df_analytics[['year', 'dtref']].drop_duplicates()

df_year_round['row_number'] = df_year_round.sort_values('dtref', ascending=False).groupby('year').cumcount()

df_year_round = df_year_round[df_year_round['row_number'] > 1]
df_year_round = df_year_round.drop('row_number', axis=1)
# %%

df_driver_year = df_analytics[['driverid', 'year', 'FlChampion']].drop_duplicates()

train, test = model_selection.train_test_split(df_driver_year, random_state=42, train_size=.8, stratify=df_driver_year['FlChampion'])

df_train = train.merge(df_analytics).merge(df_year_round, how='inner')
df_test = test.merge(df_analytics).merge(df_year_round, how='inner')

features = df_train.columns[4:]

X_train, y_train = df_train[features], df_train['FlChampion']
X_test, y_test = df_test[features], df_test['FlChampion']
X_oot, y_oot = df_oot[features], df_oot['FlChampion']
# %%
isna = X_train.isna().sum()
isna[isna > 0]
# %%
missing = imputation.ArbitraryNumberImputer(-10000, variables = X_train.columns.tolist())

clf = ensemble.RandomForestClassifier(
   min_samples_leaf=50, 
   n_estimators=500, 
   random_state=42, 
   n_jobs=4)

# clf = ensemble.AdaBoostClassifier(
#     n_estimators= 500, 
#     random_state= 42, 
#     learning_rate= 0.01)

model = pipeline.Pipeline(steps=[
    ('Imputation', missing), ('Random Forest', clf)
])
# %%
with mlflow.start_run():
    model.fit(X_train, y_train)
    pred_train = model.predict(X_train)
    pred_proba_train = model.predict_proba(X_train)[:,1]
    auc_train = metrics.roc_auc_score(y_train, pred_proba_train)
    roc_train = metrics.roc_curve(y_train, pred_proba_train)

    mlflow.log_metric('ROC Train', auc_train)

    pred_test = model.predict(X_test)
    pred_proba_test = model.predict_proba(X_test)[:,1]
    auc_test = metrics.roc_auc_score(y_test, pred_proba_test)
    roc_test = metrics.roc_curve(y_test, pred_proba_test)

    mlflow.log_metric('ROC Test', auc_test)

    pred_oot = model.predict(X_oot)
    pred_proba_oot = model.predict_proba(X_oot)[:,1]
    auc_oot = metrics.roc_auc_score(y_oot, pred_proba_oot)
    roc_oot = metrics.roc_curve(y_oot, pred_proba_oot)

    mlflow.log_metric('ROC Out Of Time', auc_oot)

    plt.figure(dpi=300)
    plt.plot(roc_train[0], roc_train[1])
    plt.plot(roc_test[0], roc_test[1])
    plt.plot(roc_oot[0], roc_oot[1])
    plt.legend([f'Treino: {auc_train:.2f}', f'Teste: {auc_test:.2f}', f'Out Of Time: {auc_oot:.2f}'])
    plt.grid(True)
    plt.title('Curva ROC')
    plt.savefig('roc_curve.png')
    mlflow.log_artifact('roc_curve.png')

    feature_importance = pd.Series(clf.feature_importances_, index=X_train.columns)
    feature_importance = feature_importance.sort_values(ascending=False)
    feature_importance.to_markdown('feature_importance.md')
    mlflow.log_artifact('feature_importance.md')

    trusted_types = [
        "feature_engine.imputation.arbitrary_number.ArbitraryNumberImputer",
        "sklearn.tree._tree.Tree",
    ]

    model.fit(df[features], df['FlChampion'])

    mlflow.sklearn.log_model(model, name=f'{clf.__class__.__name__}_model', skops_trusted_types=trusted_types, registered_model_name="F1_Driver_Champion"
)
# %%
data = df[df['dtref'] > '2025-01-01'].astype(str).fillna(value=-10000)
data['id'] = data['driverid'] + '_' + data['dtref']
payload = {'values': data.to_dict(orient='records')}
payload

# %%
import requests

resp = requests.post('http://127.0.0.1:8000/predict', json=payload)
print(resp.status_code)
print(resp.json())
# %%
