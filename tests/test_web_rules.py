import os
import unittest

os.environ["DATABASE_URL"]="sqlite:///:memory:"
os.environ["ADMIN_EMAIL"]="owner@example.com"
os.environ["OWNER_EMAIL"]="owner@example.com"
os.environ["ADMIN_PASSWORD"]="ownerpass"
os.environ["JWT_SECRET"]="test-secret-long-enough-for-jwt"

from webapp.app import app, db, User, Customer, Supplier, Product, State, City
from werkzeug.security import generate_password_hash


class WebRulesTest(unittest.TestCase):
    def setUp(self):
        app.config["TESTING"]=True
        self.client=app.test_client()
        with app.app_context():
            db.drop_all();db.create_all()
            u=User(name="Usuario",email="user@example.com",password_hash=generate_password_hash("oldpass"),role="USER",approved=True)
            db.session.add(u);db.session.commit()
        r=self.client.post("/api/auth/login",json={"email":"user@example.com","password":"oldpass"})
        self.token=r.get_json()["token"];self.auth={"Authorization":"Bearer "+self.token}

    def test_sale_requires_valid_customer(self):
        with app.app_context():
            p=Product(name="Produto",price=10,cost=5,stock=5);db.session.add(p);db.session.commit();pid=p.id
        r=self.client.post("/api/sales",json={"customer_id":999,"items":[{"product_id":pid,"quantity":1}]},headers=self.auth)
        self.assertEqual(r.status_code,400)

    def test_sale_rejects_insufficient_stock(self):
        with app.app_context():
            c=Customer(name="Cliente",document="123",phone="123",address="Rua",city_id=None,active=True);p=Product(name="Produto",price=10,cost=5,stock=1);db.session.add_all([c,p]);db.session.commit();cid=c.id;pid=p.id
        r=self.client.post("/api/sales",json={"customer_id":cid,"items":[{"product_id":pid,"quantity":2}]},headers=self.auth)
        self.assertEqual(r.status_code,400)

    def test_purchase_requires_valid_supplier(self):
        with app.app_context():
            p=Product(name="Produto",price=10,cost=5,stock=1);db.session.add(p);db.session.commit();pid=p.id
        r=self.client.post("/api/purchases",json={"supplier_id":999,"items":[{"product_id":pid,"quantity":1,"unit_cost":5}]},headers=self.auth)
        self.assertEqual(r.status_code,400)

    def test_sale_updates_stock_and_finance(self):
        with app.app_context():
            c=Customer(name="Cliente",document="123",phone="123",address="Rua",city_id=None,active=True);p=Product(name="Produto",price=10,cost=5,stock=5);db.session.add_all([c,p]);db.session.commit();cid=c.id;pid=p.id
        r=self.client.post("/api/sales",json={"customer_id":cid,"items":[{"product_id":pid,"quantity":2}]},headers=self.auth)
        self.assertEqual(r.status_code,201,r.get_json())
        with app.app_context():
            self.assertEqual(Product.query.get(pid).stock,3)
        cash=self.client.get("/api/cash",headers=self.auth)
        self.assertEqual(cash.status_code,200)
        self.assertEqual(len(cash.get_json()),1)

    def test_report_pdf_and_purchases_history(self):
        r=self.client.get("/api/reports/pdf?kind=cash&charts=0",headers=self.auth)
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.mimetype,"application/pdf")
        self.assertEqual(self.client.get("/api/purchases",headers=self.auth).status_code,200)

    def test_cpf_cnpj_and_blank_validation(self):
        with app.app_context():
            state=State(name="PR");db.session.add(state);db.session.flush();city=City(name="Umuarama",state_id=state.id);db.session.add(city);db.session.commit();city_id=city.id
        r=self.client.post("/api/customers",json={"name":"Cliente","document":"11111111111","phone":"123","address":"Rua","city_id":1},headers=self.auth)
        self.assertEqual(r.status_code,400)
        r=self.client.post("/api/customers",json={"name":"","document":"52998224725","phone":"123","address":"Rua","city_id":city_id},headers=self.auth)
        self.assertEqual(r.status_code,400)
        r=self.client.post("/api/customers",json={"name":"Cliente","document":"52998224725","phone":"123","address":"Rua","city_id":city_id},headers=self.auth)
        self.assertEqual(r.status_code,201,r.get_json())
        r=self.client.post("/api/suppliers",json={"name":"Fornecedor","document":"11222333000181","phone":"123","address":"Rua","city_id":city_id},headers=self.auth)
        self.assertEqual(r.status_code,201,r.get_json())
        r=self.client.post("/api/employees",json={"name":"Funcionario","document":"52998224725","phone":"123","position":"Vendedor"},headers=self.auth)
        self.assertEqual(r.status_code,201,r.get_json())

    def test_product_requires_category_and_nonblank_fields(self):
        r=self.client.post("/api/products",json={"name":"Produto","code":"P1","category_id":0,"price":10,"cost":5,"stock":2},headers=self.auth)
        self.assertEqual(r.status_code,400)
        r=self.client.post("/api/products",json={"name":"","code":"P1","category_id":1,"price":10,"cost":5,"stock":2},headers=self.auth)
        self.assertEqual(r.status_code,400)


if __name__=="__main__":
    unittest.main()
