import tempfile
import unittest
from pathlib import Path
from fox_erp.database import Database
from fox_erp.services import ERP


class ERPTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.erp=ERP(Database(Path(self.tmp.name)/"test.db"))
        self.assertTrue(self.erp.login("admin","admin123"))

    def tearDown(self):
        self.erp.db.close()
        self.tmp.cleanup()

    def test_sale_updates_stock_and_finance(self):
        p=self.erp.save_product("Produto",10,5,10,1)
        eid=self.erp.save_entity("CLIENTE","Cliente")
        cid=self.erp.execute("INSERT INTO clientes(entidade_id) VALUES(?)",(eid,))
        vid=self.erp.sale(cid,[(p,2)])
        self.assertGreater(vid,0)
        self.assertEqual(self.erp.query("SELECT estoque FROM produtos WHERE id=?",(p,))[0]["estoque"],8)
        self.assertEqual(self.erp.query("SELECT COUNT(*) n FROM movimentacoes_financeiras WHERE tipo='RECEITA'")[0]["n"],1)

    def test_sale_rejects_insufficient_stock(self):
        p=self.erp.save_product("Produto",10,5,1,1)
        eid=self.erp.save_entity("CLIENTE","Cliente")
        cid=self.erp.execute("INSERT INTO clientes(entidade_id) VALUES(?)",(eid,))
        with self.assertRaises(ValueError):
            self.erp.sale(cid,[(p,2)])

    def test_purchase_updates_stock(self):
        p=self.erp.save_product("Produto",10,5,1,1)
        eid=self.erp.save_entity("FORNECEDOR","Fornecedor")
        fid=self.erp.execute("INSERT INTO fornecedores(entidade_id) VALUES(?)",(eid,))
        self.erp.purchase(fid,[(p,3,5)])
        self.assertEqual(self.erp.query("SELECT estoque FROM produtos WHERE id=?",(p,))[0]["estoque"],4)


if __name__=="__main__":
    unittest.main()
