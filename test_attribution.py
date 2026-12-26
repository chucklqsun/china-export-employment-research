import json, math, unittest
import pandas as pd
from attribution import load_attribution,split_volume_unit_value,report_rows
from analyze import OUT
class AttributionChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d=pd.read_parquet(OUT/'commodity_trends.parquet')
        c=d.query("period=='202611' and currency=='CNY'").drop(columns=['trailing3_yoy','trailing12_yoy'])
        u=d.query("period=='202611' and currency=='USD'")[['commodity','trailing3_yoy','trailing12_yoy']]
        cls.snapshot=c.merge(u,on='commodity',how='left')
    def test_complete(self):
        a=load_attribution(self.snapshot,'202611')
        self.assertEqual(len(a['rows']),31)
        self.assertEqual(len(set(r['commodity_cn'] for r in a['rows'])),31)
    def test_block_incomplete(self):
        with self.assertRaises(ValueError):load_attribution(self.snapshot.iloc[:-1],'202611')
    def test_exact_symmetric(self):
        count=0
        for r in self.snapshot.itertuples():
            q=split_volume_unit_value(r)
            if q is not None:
                self.assertTrue(math.isclose(sum(q),r.ytd_delta,abs_tol=1e-7));count+=1
        self.assertEqual(count,17)
    def test_missing_qty_is_unknown(self):
        r=next(self.snapshot.query("commodity_cn=='服装及衣着附件'").itertuples())
        self.assertIsNone(split_volume_unit_value(r))
    def test_all_have_sources(self):
        a,rows=report_rows(self.snapshot,'202611')
        self.assertTrue(all('GACC' in r['refs'] and len(r['refs'])>=2 for _,_,r in rows))
if __name__=='__main__':unittest.main()
