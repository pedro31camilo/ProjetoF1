# %%
import nekt
import os
import dotenv
from tqdm import tqdm
# %%
nekt.data_access_token = '575qwCWPxzi5JjfIf3kY8eUqrGdKAMKWUf8ZfMmi5mdwZStcPSlaXoZqoQleAm0Y6gM5EqSDEix8gjoNGvkuMahx80PvDFv3LdasVVX3G3YZRQIRh5bYneOCxsjfZ3m7PSbkwbrwjhasJh4W4KFqWQ385oh5Ty9lPtBzi7uFx9z67rHRVF08RCzoAkopIEcC19iqh7VHDXSu4pMggyGM9wxq6ptzHx6WsdZQWEZ2WqPlZUqYwcINcPAtq5ZEKYMc'
# %%
nekt.engine = 'spark'
# %%
query_dates = """
SELECT DISTINCT date(date) as dtRef
FROM `f1_results`
WHERE year(date) = '{year}'
ORDER BY 1
"""

#Query de Feature Store
query = """
WITH results_until_data as (
  SELECT *
  FROM `f1_results`
  WHERE date(date) <= date('{date}')
  ORDER BY date DESC
),
results_drivers_selected as (
  SELECT DISTINCT DriverId
  FROM results_until_data
  WHERE year >= (SELECT MAX(year) - 2 FROM results_until_data)
),
tb_results as (
  SELECT t2.*
  FROM results_drivers_selected AS t1
  INNER JOIN results_until_data AS t2
  ON t1.driverid = t2.driverid
  ORDER BY year
),
tb_life as (
  SELECT driverid,
    count(DISTINCT year) as qtd_seasons,
    count(*) as qtd_sessions,
    sum(case when status = 'Finished' or status LIKE '+%' then 1 else 0 end) as Total_Finished_Sessions,
    sum(case when mode = 'Race' then 1 else 0 end) as qtd_sessions_race,
    sum(case when (status = 'Finished' or status LIKE '+%') and mode = 'Race' then 1 else 0 end) as Total_Finished_Sessions_Race,
    sum(case when mode = 'Sprint' then 1 else 0 end) as qtd_sessions_sprint,
    sum(case when (status = 'Finished' or status LIKE '+%') and mode = 'Sprint' then 1 else 0 end) as Total_Finished_Sessions_Sprint,
    sum(case when position = 1 then 1 else 0 end) as Total_1Pos,
    sum(case when position = 1 and mode = 'Race' then 1 else 0 end) as Total_1Pos_Race,
    sum(case when position = 1 and mode = 'Sprint' then 1 else 0 end) as Total_1Pos_Sprint,
    sum(case when position <= 3 then 1 else 0 end) as Total_Podio, 
    sum(case when position <= 3 and mode = 'Race' then 1 else 0 end) as Total_Podio_Race, 
    sum(case when position <= 3 and mode = 'Sprint' then 1 else 0 end) as Total_Podio_Sprint,
    sum(case when position <= 5 then 1 else 0 end) as Total_Top_5, 
    sum(case when position <= 5 and mode = 'Race' then 1 else 0 end) as Total_Top_5_Race, 
    sum(case when position <= 5 and mode = 'Sprint' then 1 else 0 end) as Total_Top_5_Sprint,
    sum(case when gridposition <= 5 then 1 else 0 end) as Total_Top_5_Grid, 
    sum(case when gridposition <= 5 and mode = 'Race' then 1 else 0 end) as Total_Top_5_Grid_Race, 
    sum(case when gridposition <= 5 and mode = 'Sprint' then 1 else 0 end) as Total_Top_5_Grid_Sprint,
    sum(points) as PontuacaoTotal,
    sum(case when mode = 'Race' then points end) as PontuacaoTotal_Race,
    sum(case when mode = 'Sprint' then points end) as PontuacaoTotal_Sprint,
    avg(gridposition) as avg_gridposition,
    avg(case when mode = 'Race' then gridposition end) as avg_gridposition_Race,
    avg(case when mode = 'Sprint' then gridposition end) as avg_gridposition_Sprint,
    avg(position) as avg_position,
    avg(case when mode = 'Race' then position end) as avg_position_Race,
    avg(case when mode ='Sprint' then position end) as avg_position_Sprint,
    sum(case when gridposition = 1 then 1 else 0 end) as Total_Poles,
    sum(case when gridposition = 1 and position = 1 then 1 else 0 end) as Total_Poles_Win,
    sum(case when gridposition = 1 and position = 1 and mode = 'Race' then 1 else 0 end) as Total_Poles_Win_Race,
    sum(case when gridposition = 1 and position = 1 and mode = 'Sprint' then 1 else 0 end) as Total_Poles_Win_Sprint,
    sum(case when gridposition = 1 and mode = 'Race' then 1 else 0 end) as Total_Poles_Race,  
    sum(case when gridposition = 1 and mode = 'Sprint' then 1 else 0 end) as Total_Poles_Sprint,
    sum(case when points >= 0 then 1 else 0 end) as Session_With_Points,
    sum(case when points >= 0 and mode = 'Race' then 1 else 0 end) as Session_With_Points_Race,
    sum(case when points >= 0 and mode = 'Sprint' then 1 else 0 end) as Session_With_Points_Sprint,
    sum(case when position < gridposition then 1 else 0 end) as Total_Sessions_With_Overtakes,
    sum(case when position < gridposition and mode = 'Race' then 1 else 0 end) as Total_Sessions_With_Overtakes_Race,
    sum(case when position < gridposition and mode = 'Sprint' then 1 else 0 end) as Total_Sessions_With_Overtakes_Sprint,
    avg(gridposition - position) as AVG_Overtakes,
    avg(case when mode = 'Race' then gridposition - position end) as AVG_Overtakes_Race,
    avg(case when mode = 'Sprint' then gridposition - position end) as AVG_Overtakes_Sprint
  FROM tb_results
  GROUP BY driverid
)
SELECT date('{date}') as DtRef, *
FROM tb_life
ORDER BY driverId
"""
#Carregamento das tabelas necessárias para a query
nekt.load_table(layer_name='Bronze', table_name='f1_results').createOrReplaceTempView('f1_results')

#Sessão Spark
spark = nekt.get_spark_session()

years = list(range(1991, 2026))

for y in years:
  dates = spark.sql(query_dates.format(year=y)).toPandas()['dtRef'].astype(str).tolist()

  df_all = spark.sql(query.format(date=dates.pop(0)))

  for dt in tqdm(dates):
    df_all = df_all.union(spark.sql(query.format(date=dt)))

  #Salva DataFrame resultante da query
  nekt.save_table(
      df=df_all,
      layer_name='Silver',
      table_name='fs_f1_driver_life',
      folder_name='F1',
  )
  del(df_all)
# %%
