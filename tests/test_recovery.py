import os
from datetime import datetime, timedelta
import unittest

os.environ["DATABASE_URL"]="sqlite:///:memory:"
os.environ["ADMIN_EMAIL"]="owner@example.com"
os.environ["OWNER_EMAIL"]="owner@example.com"
os.environ["ADMIN_PASSWORD"]="ownerpass"
os.environ["JWT_SECRET"]="test-secret"

from webapp.app import app, db, User, PasswordRecoveryRequest, AuditLog


class RecoveryTest(unittest.TestCase):
    def setUp(self):
        app.config["TESTING"]=True
        self.client=app.test_client()
        with app.app_context():
            db.drop_all();db.create_all()
            owner=User(name="Owner",email="owner@example.com",password_hash="x",role="ADMIN",approved=True,is_principal_owner=True)
            user=User(name="Usuario Teste",email="user@example.com",password_hash="x",role="USER",approved=True)
            db.session.add_all([owner,user]);db.session.commit()
            from werkzeug.security import generate_password_hash
            owner.password_hash=generate_password_hash("ownerpass")
            user.password_hash=generate_password_hash("oldpass")
            db.session.commit()
        self.owner_token=self.login("owner@example.com","ownerpass")
        self.user_token=self.login("user@example.com","oldpass")

    def login(self,email,password):
        r=self.client.post("/api/auth/login",json={"email":email,"password":password})
        self.assertEqual(r.status_code,200,r.get_json())
        return r.get_json()["token"]

    def request(self,email="user@example.com",ident="Usuario Teste",new="newpass123"):
        return self.client.post("/api/auth/recovery/request",json={"email":email,"identification":ident,"new_password":new})

    def auth(self,token):
        return {"Authorization":"Bearer "+token}

    def test_request_pending_old_password_valid_new_password_invalid(self):
        r=self.request();self.assertEqual(r.status_code,200)
        with app.app_context():
            req=PasswordRecoveryRequest.query.filter_by(status="PENDING").first()
            self.assertIsNotNone(req);self.assertIsNotNone(req.pending_password_hash)
        self.assertEqual(self.client.post("/api/auth/login",json={"email":"user@example.com","password":"oldpass"}).status_code,200)
        self.assertEqual(self.client.post("/api/auth/login",json={"email":"user@example.com","password":"newpass123"}).status_code,401)

    def test_owner_approve_activates_new_password_and_invalidates_old(self):
        self.request()
        with app.app_context():rid=PasswordRecoveryRequest.query.filter_by(status="PENDING").first().id
        r=self.client.post(f"/api/admin/recovery/{rid}/approve",json={"admin_password":"ownerpass"},headers=self.auth(self.owner_token))
        self.assertEqual(r.status_code,200,r.get_json())
        self.assertEqual(self.client.post("/api/auth/login",json={"email":"user@example.com","password":"newpass123"}).status_code,200)
        self.assertEqual(self.client.post("/api/auth/login",json={"email":"user@example.com","password":"oldpass"}).status_code,401)
        self.assertEqual(self.client.get("/api/dashboard",headers=self.auth(self.user_token)).status_code,401)
        login=self.client.post("/api/auth/login",json={"email":"user@example.com","password":"newpass123"}).get_json()
        self.assertTrue(any("Senha recuperada" in n["title"] for n in login["notifications"]))

    def test_reject_keeps_old_password_and_discards_pending(self):
        self.request()
        with app.app_context():rid=PasswordRecoveryRequest.query.filter_by(status="PENDING").first().id
        r=self.client.post(f"/api/admin/recovery/{rid}/reject",json={"admin_password":"ownerpass","reason":"Dados inconsistentes"},headers=self.auth(self.owner_token))
        self.assertEqual(r.status_code,200,r.get_json())
        self.assertEqual(self.client.post("/api/auth/login",json={"email":"user@example.com","password":"oldpass"}).status_code,200)
        self.assertEqual(self.client.post("/api/auth/login",json={"email":"user@example.com","password":"newpass123"}).status_code,401)

    def test_self_approval_and_secondary_admin_forbidden(self):
        self.request(email="owner@example.com",ident="Owner",new="ownernew123")
        with app.app_context():rid=PasswordRecoveryRequest.query.filter_by(status="PENDING").first().id
        r=self.client.post(f"/api/admin/recovery/{rid}/approve",json={"admin_password":"ownerpass"},headers=self.auth(self.owner_token))
        self.assertEqual(r.status_code,403)
        with app.app_context():
            from werkzeug.security import generate_password_hash
            secondary=User(name="Gerente",email="manager@example.com",password_hash=generate_password_hash("managerpass"),role="ADMIN",approved=True,is_principal_owner=False)
            db.session.add(secondary);db.session.commit()
        manager=self.login("manager@example.com","managerpass")
        self.assertEqual(self.client.get("/api/admin/recovery/pending",headers=self.auth(manager)).status_code,403)
        self.assertEqual(self.client.post(f"/api/admin/recovery/{rid}/approve",json={"admin_password":"managerpass"},headers=self.auth(manager)).status_code,403)

    def test_expired_duplicate_and_nonpermission(self):
        self.request();self.request()
        with app.app_context():
            req=PasswordRecoveryRequest.query.filter_by(status="PENDING").first();self.assertEqual(PasswordRecoveryRequest.query.filter_by(status="PENDING").count(),1)
            req.expires_at=datetime.utcnow()-timedelta(seconds=1);rid=req.id;db.session.commit()
        r=self.client.post(f"/api/admin/recovery/{rid}/approve",json={"admin_password":"ownerpass"},headers=self.auth(self.owner_token))
        self.assertEqual(r.status_code,400)
        self.assertEqual(self.client.get("/api/admin/recovery/pending",headers=self.auth(self.user_token)).status_code,403)

    def test_audit_records_request_and_approval(self):
        self.request()
        with app.app_context():rid=PasswordRecoveryRequest.query.filter_by(status="PENDING").first().id
        self.client.post(f"/api/admin/recovery/{rid}/approve",json={"admin_password":"ownerpass"},headers=self.auth(self.owner_token))
        with app.app_context():
            actions={x.action for x in AuditLog.query.all()}
            self.assertIn("RECOVERY_REQUESTED",actions);self.assertIn("RECOVERY_APPROVED",actions)


if __name__=="__main__":
    unittest.main()
