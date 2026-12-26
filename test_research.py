import unittest
from pathlib import Path
import pandas as pd
import numpy as np
import analyze
class ResearchTests(unittest.TestCase):
 def setUp(self):
  self.d=pd.read_parquet(analyze.OUT/'commodity_trends.parquet')
  self.c=self.d.query("period=='202611' and currency=='CNY'").set_index('commodity_cn')
 def test_key_uniqueness(self):
  self.assertEqual(self.d.duplicated(['currency','commodity','period']).sum(),0)
 def test_actual_coverage(self):
  self.assertEqual(len(self.c),31);self.assertEqual(self.c.ytd_qty.notna().sum(),17)
  self.assertEqual(int(self.d.query("period=='202611' and currency=='USD'").trailing3_yoy.notna().sum()),31)
  self.assertEqual(int(self.d.query("period=='202611' and currency=='USD'").trailing12_yoy.notna().sum()),30)
 def test_value_quantity(self):
  a=self.c.loc['集成电路'];self.assertAlmostEqual(a.ytd_calc_yoy,102.6,places=1)
  self.assertAlmostEqual(a.unit_value_yoy,96.47,places=1)
  self.assertAlmostEqual(self.c.loc['汽车（含底盘）'].qty_calc_yoy,49.03,places=1)
  self.assertTrue(np.isnan(self.c.loc['服装及衣着附件'].qty_calc_yoy))
 def test_no_aggregate_double_count(self):
  l=self.c[self.c.labor7_proxy];self.assertEqual(len(l),7);self.assertAlmostEqual(l.ytd_value.sum(),37945.6,places=1)
  self.assertTrue((l.kind=='product').all())
 def test_duckdb_parquet_parity(self):
  import duckdb
  with duckdb.connect(str(analyze.OUT/'trade_research.duckdb'),read_only=True) as con:
   self.assertEqual(con.execute('select count(*) from commodity_trends').fetchone()[0],len(self.d))
 def test_employment(self):
  self.assertAlmostEqual(self.c.loc['服装及衣着附件'].employees_per_100m_cny_revenue,234.28,places=1)
  self.assertAlmostEqual(self.c.loc['汽车（含底盘）'].employees_per_100m_cny_revenue,52.81,places=1)
if __name__=='__main__':unittest.main()
