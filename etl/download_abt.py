# %%
import nekt
import os
import dotenv

dotenv.load_dotenv()
NEKT_TOKEN = os.getenv('NEKT_TOKEN')
# %%
nekt.data_access_token = NEKT_TOKEN
# %%
nekt.engine = 'spark'
# %%
spark = nekt.get_spark_session()
# %%

nekt.load_table(layer_name='Silver', table_name='fs_f1_driver_all').createOrReplaceTempView('fs_f1_driver_all')
nekt.load_table(layer_name='Silver', table_name='f1_champions').createOrReplaceTempView('f1_champions')

query = """
    WITH tb_abt as (
        SELECT tb_all.*, coalesce(tb_champ.rankDriver, 0) as FlChampion

        FROM `fs_f1_driver_all` as tb_all

        LEFT JOIN `f1_champions` as tb_champ
        ON tb_all.driverid = tb_champ.driverid
        AND EXTRACT(YEAR FROM tb_all.dtref) = tb_champ.year

        WHERE tb_all.dtref >= date('2000-01-01')
        AND tb_all.dtref < date('2026-01-01')
    )
    SELECT * FROM tb_abt
"""

df = spark.sql(query).toPandas()
# %%
df.to_csv("../data/abt_f1_drivers_champion.csv",
          index=False,
          sep=";")
# %%
