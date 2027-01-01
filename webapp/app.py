import os, secrets, hashlib
from datetime import datetime, timedelta
from flask import Flask, request, jsonify, redirect
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
from flask_jwt_extended import JWTManager, create_access_token, jwt_required, get_jwt_identity
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy import inspect, text

app=Flask(__name__)
database_url=os.getenv("DATABASE_URL","sqlite:///fox_erp_web.db")
if database_url.startswith("postgres://"):
    database_url=database_url.replace("postgres://","postgresql+psycopg2://",1)
elif database_url.startswith("postgresql://"):
    database_url=database_url.replace("postgresql://","postgresql+psycopg2://",1)
app.config["SQLALCHEMY_DATABASE_URI"]=database_url
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"]=False
app.config["JWT_SECRET_KEY"]=os.getenv("JWT_SECRET","change-this-jwt-secret")
app.config["JWT_ACCESS_TOKEN_EXPIRES"]=timedelta(hours=8)
db=SQLAlchemy(app); CORS(app,resources={r"/api/*":{"origins":"*"}}); jwt=JWTManager(app)
ADMIN_EMAIL=os.getenv("ADMIN_EMAIL","estevaoalvesleo@gmail.com")
OWNER_EMAIL=os.getenv("OWNER_EMAIL",ADMIN_EMAIL).strip().lower()
FRONTEND_URL=os.getenv("FRONTEND_URL","https://htmlleo.github.io/fox-erp-enterprise/")

class User(db.Model):
    id=db.Column(db.Integer,primary_key=True); name=db.Column(db.String(120),nullable=False)
    email=db.Column(db.String(180),unique=True,nullable=False,index=True)
    password_hash=db.Column(db.String(255),nullable=False); role=db.Column(db.String(20),default="USER")
    approved=db.Column(db.Boolean,default=False); active=db.Column(db.Boolean,default=True)
    created_at=db.Column(db.DateTime,default=datetime.utcnow)
    is_principal_owner=db.Column(db.Boolean,default=False,nullable=False)
    token_version=db.Column(db.Integer,default=1,nullable=False)
class Customer(db.Model):
    id=db.Column(db.Integer,primary_key=True); name=db.Column(db.String(150),nullable=False)
    document=db.Column(db.String(30)); phone=db.Column(db.String(30)); active=db.Column(db.Boolean,default=True)
class Supplier(db.Model):
    id=db.Column(db.Integer,primary_key=True); name=db.Column(db.String(150),nullable=False)
    document=db.Column(db.String(30)); phone=db.Column(db.String(30)); active=db.Column(db.Boolean,default=True)
class Product(db.Model):
    id=db.Column(db.Integer,primary_key=True); name=db.Column(db.String(150),nullable=False)
    code=db.Column(db.String(40),unique=True); price=db.Column(db.Float,default=0); cost=db.Column(db.Float,default=0)
    stock=db.Column(db.Integer,default=0); active=db.Column(db.Boolean,default=True)
class Sale(db.Model):
    id=db.Column(db.Integer,primary_key=True); customer_id=db.Column(db.Integer,db.ForeignKey("customer.id"),nullable=False)
    user_id=db.Column(db.Integer,db.ForeignKey("user.id"),nullable=False); total=db.Column(db.Float,nullable=False)
    created_at=db.Column(db.DateTime,default=datetime.utcnow)
class SaleItem(db.Model):
    id=db.Column(db.Integer,primary_key=True); sale_id=db.Column(db.Integer,db.ForeignKey("sale.id"),nullable=False)
    product_id=db.Column(db.Integer,db.ForeignKey("product.id"),nullable=False); quantity=db.Column(db.Integer,nullable=False)
    unit_price=db.Column(db.Float,nullable=False)
class Purchase(db.Model):
    id=db.Column(db.Integer,primary_key=True); supplier_id=db.Column(db.Integer,db.ForeignKey("supplier.id"),nullable=False)
    user_id=db.Column(db.Integer,db.ForeignKey("user.id"),nullable=False); total=db.Column(db.Float,nullable=False)
    created_at=db.Column(db.DateTime,default=datetime.utcnow)
class PurchaseItem(db.Model):
    id=db.Column(db.Integer,primary_key=True); purchase_id=db.Column(db.Integer,db.ForeignKey("purchase.id"),nullable=False)
    product_id=db.Column(db.Integer,db.ForeignKey("product.id"),nullable=False); quantity=db.Column(db.Integer,nullable=False)
    unit_cost=db.Column(db.Float,nullable=False)
class Financial(db.Model):
    id=db.Column(db.Integer,primary_key=True); kind=db.Column(db.String(10),nullable=False)
    value=db.Column(db.Float,nullable=False); description=db.Column(db.String(255),nullable=False)
    created_at=db.Column(db.DateTime,default=datetime.utcnow)
class Account(db.Model):
    id=db.Column(db.Integer,primary_key=True); kind=db.Column(db.String(10),nullable=False)
    value=db.Column(db.Float,nullable=False); due=db.Column(db.Date,nullable=False); paid=db.Column(db.Boolean,default=False)
class ApprovalToken(db.Model):
    id=db.Column(db.Integer,primary_key=True); user_id=db.Column(db.Integer,db.ForeignKey("user.id"),nullable=False)
    token=db.Column(db.String(64),unique=True,index=True); action=db.Column(db.String(10)); expires=db.Column(db.DateTime)
class PasswordRecoveryRequest(db.Model):
    id=db.Column(db.Integer,primary_key=True); user_id=db.Column(db.Integer,db.ForeignKey("user.id"),nullable=False,index=True)
    identification=db.Column(db.String(150),nullable=False); token_hash=db.Column(db.String(64),nullable=False,index=True)
    pending_password_hash=db.Column(db.String(255)); status=db.Column(db.String(20),default="PENDING",nullable=False,index=True)
    created_at=db.Column(db.DateTime,default=datetime.utcnow,nullable=False); expires_at=db.Column(db.DateTime,nullable=False)
    resolved_at=db.Column(db.DateTime); admin_id=db.Column(db.Integer,db.ForeignKey("user.id")); rejection_reason=db.Column(db.String(255))
class RecoveryAttempt(db.Model):
    id=db.Column(db.Integer,primary_key=True); email=db.Column(db.String(180),nullable=False,index=True)
    ip=db.Column(db.String(45)); attempted_at=db.Column(db.DateTime,default=datetime.utcnow,nullable=False)
class AuditLog(db.Model):
    id=db.Column(db.Integer,primary_key=True); actor_id=db.Column(db.Integer,db.ForeignKey("user.id"))
    action=db.Column(db.String(80),nullable=False,index=True); target_user_id=db.Column(db.Integer,db.ForeignKey("user.id"))
    request_id=db.Column(db.Integer,db.ForeignKey("password_recovery_request.id")); details=db.Column(db.String(255))
    created_at=db.Column(db.DateTime,default=datetime.utcnow,nullable=False)
class Notification(db.Model):
    id=db.Column(db.Integer,primary_key=True); user_id=db.Column(db.Integer,db.ForeignKey("user.id"),nullable=False,index=True)
    title=db.Column(db.String(120),nullable=False); message=db.Column(db.String(255),nullable=False)
    read=db.Column(db.Boolean,default=False,nullable=False); created_at=db.Column(db.DateTime,default=datetime.utcnow,nullable=False)

def audit(actor_id,action,target_user_id=None,request_id=None,details=None):
    db.session.add(AuditLog(actor_id=actor_id,action=action,target_user_id=target_user_id,request_id=request_id,details=details))

def notify(user_id,title,message):
    db.session.add(Notification(user_id=user_id,title=title,message=message))

def admin_required(fn):
    @jwt_required()
    def wrapped(*a,**k):
        u=User.query.get(int(get_jwt_identity()))
        if not u or u.role!="ADMIN":return jsonify(error="Acesso negado"),403
        return fn(*a,**k)
    wrapped.__name__=fn.__name__;return wrapped

def owner_required(fn):
    @jwt_required()
    def wrapped(*a,**k):
        u=User.query.get(int(get_jwt_identity()))
        if not u or not u.is_principal_owner or u.email.lower()!=OWNER_EMAIL:return jsonify(error="Acesso exclusivo do administrador principal"),403
        return fn(*a,**k)
    wrapped.__name__=fn.__name__;return wrapped

@jwt.user_lookup_loader
def load_user(jwt_header,jwt_data):
    identity=jwt_data["sub"]
    u=User.query.get(int(identity))
    if not u or jwt_data.get("version")!=u.token_version:return None
    return u

@app.post("/api/auth/register")
def register():
    d=request.get_json(silent=True) or {};name=(d.get("name") or "").strip();email=(d.get("email") or "").strip().lower();password=d.get("password") or ""
    if len(name)<3 or "@" not in email or len(password)<8:return jsonify(error="Nome, email ou senha inválidos"),400
    if User.query.filter_by(email=email).first():return jsonify(error="Email já cadastrado"),409
    u=User(name=name,email=email,password_hash=generate_password_hash(password),approved=False)
    db.session.add(u);db.session.flush()
    db.session.commit()
    return jsonify(message="Cadastro enviado. Aguarde aprovação do administrador."),201

@app.post("/api/auth/login")
def login():
    d=request.get_json(silent=True) or {};email=(d.get("email") or "").strip().lower();password=d.get("password") or ""
    u=User.query.filter_by(email=email).first()
    if not u or not check_password_hash(u.password_hash,password) or not u.active:
        return jsonify(error="Email ou senha inválidos"),401
    if not u.approved:return jsonify(error="Cadastro aguardando aprovação"),403
    notifications=[{"id":x.id,"title":x.title,"message":x.message,"created_at":x.created_at.isoformat()} for x in Notification.query.filter_by(user_id=u.id,read=False).order_by(Notification.created_at.desc()).all()]
    return jsonify(token=create_access_token(identity=str(u.id),additional_claims={"version":u.token_version}),user={"id":u.id,"name":u.name,"email":u.email,"role":u.role,"owner":u.is_principal_owner},notifications=notifications)

@app.get("/api/auth/me")
@jwt_required()
def auth_me():
    u=User.query.get(int(get_jwt_identity()))
    notifications=[{"id":x.id,"title":x.title,"message":x.message,"created_at":x.created_at.isoformat()} for x in Notification.query.filter_by(user_id=u.id,read=False).order_by(Notification.created_at.desc()).all()]
    return jsonify(user={"id":u.id,"name":u.name,"email":u.email,"role":u.role,"owner":u.is_principal_owner},notifications=notifications)

@app.post("/api/auth/recovery/request")
def recovery_request():
    d=request.get_json(silent=True) or {};email=(d.get("email") or "").strip().lower();identification=(d.get("identification") or "").strip();password=d.get("new_password") or ""
    generic="Se os dados forem válidos, a solicitação será enviada ao administrador."
    if len(identification)<2 or len(password)<8:return jsonify(message=generic),200
    now=datetime.utcnow();ip=request.remote_addr or "unknown"
    attempts=RecoveryAttempt.query.filter(RecoveryAttempt.email==email,RecoveryAttempt.attempted_at>=now-timedelta(hours=1)).count()
    if attempts>=5:return jsonify(message=generic),200
    db.session.add(RecoveryAttempt(email=email,ip=ip));db.session.commit()
    u=User.query.filter_by(email=email,active=True).first()
    if not u:return jsonify(message=generic),200
    if identification.lower() not in (u.name.lower(),u.email.lower()):
        return jsonify(message=generic),200
    if PasswordRecoveryRequest.query.filter_by(user_id=u.id,status="PENDING").first():return jsonify(message=generic),200
    token=secrets.token_urlsafe(32);r=PasswordRecoveryRequest(user_id=u.id,identification=identification,token_hash=hashlib.sha256(token.encode()).hexdigest(),pending_password_hash=generate_password_hash(password),expires_at=now+timedelta(hours=24))
    db.session.add(r);db.session.flush();audit(None,"RECOVERY_REQUESTED",u.id,r.id,"Solicitação pendente")
    notify(u.id,"Solicitação enviada","Sua solicitação de recuperação está pendente de aprovação do administrador.")
    db.session.commit();return jsonify(message=generic),200

@app.get("/api/admin/recovery/pending")
@owner_required
def recovery_pending():
    rows=PasswordRecoveryRequest.query.filter_by(status="PENDING").order_by(PasswordRecoveryRequest.created_at.desc()).all()
    return jsonify([{"id":x.id,"name":User.query.get(x.user_id).name,"email":User.query.get(x.user_id).email,"role":User.query.get(x.user_id).role,"created_at":x.created_at.isoformat(),"expires_at":x.expires_at.isoformat(),"status":x.status} for x in rows])

@app.get("/api/admin/recovery/history")
@owner_required
def recovery_history():
    rows=PasswordRecoveryRequest.query.order_by(PasswordRecoveryRequest.created_at.desc()).all()
    return jsonify([{"id":x.id,"name":User.query.get(x.user_id).name,"email":User.query.get(x.user_id).email,"role":User.query.get(x.user_id).role,"created_at":x.created_at.isoformat(),"resolved_at":x.resolved_at.isoformat() if x.resolved_at else None,"status":x.status,"reason":x.rejection_reason,"admin_id":x.admin_id} for x in rows])

@app.post("/api/admin/recovery/<int:id>/approve")
@owner_required
def recovery_approve(id):
    d=request.get_json(silent=True) or {};admin=User.query.get(int(get_jwt_identity()));r=PasswordRecoveryRequest.query.get(id)
    if not r or r.status!="PENDING":return jsonify(error="Solicitação inválida"),400
    if not check_password_hash(admin.password_hash,d.get("admin_password") or ""):return jsonify(error="Senha do administrador inválida"),401
    if r.user_id==admin.id:return jsonify(error="O administrador principal não pode aprovar a própria solicitação"),403
    if r.expires_at<datetime.utcnow():
        r.status="EXPIRED";r.pending_password_hash=None;r.resolved_at=datetime.utcnow();audit(admin.id,"RECOVERY_EXPIRED",r.user_id,r.id);db.session.commit();return jsonify(error="Solicitação expirada"),400
    u=User.query.get(r.user_id);u.password_hash=r.pending_password_hash;u.token_version+=1;r.pending_password_hash=None;r.status="APPROVED";r.resolved_at=datetime.utcnow();r.admin_id=admin.id
    PasswordRecoveryRequest.query.filter(PasswordRecoveryRequest.user_id==u.id,PasswordRecoveryRequest.status=="PENDING",PasswordRecoveryRequest.id!=r.id).update({PasswordRecoveryRequest.status:"EXPIRED",PasswordRecoveryRequest.pending_password_hash:None,PasswordRecoveryRequest.resolved_at:datetime.utcnow()})
    audit(admin.id,"RECOVERY_APPROVED",u.id,r.id,"Nova senha ativada");notify(u.id,"Senha recuperada","Sua nova senha foi aprovada. Use-a no próximo acesso.")
    db.session.commit();return jsonify(ok=True)

@app.post("/api/admin/recovery/<int:id>/reject")
@owner_required
def recovery_reject(id):
    d=request.get_json(silent=True) or {};admin=User.query.get(int(get_jwt_identity()));r=PasswordRecoveryRequest.query.get(id)
    if not r or r.status!="PENDING":return jsonify(error="Solicitação inválida"),400
    if not check_password_hash(admin.password_hash,d.get("admin_password") or ""):return jsonify(error="Senha do administrador inválida"),401
    r.status="REJECTED";r.pending_password_hash=None;r.resolved_at=datetime.utcnow();r.admin_id=admin.id;r.rejection_reason=(d.get("reason") or "").strip() or None
    audit(admin.id,"RECOVERY_REJECTED",r.user_id,r.id,r.rejection_reason);notify(r.user_id,"Solicitação rejeitada","Sua solicitação de recuperação foi rejeitada. Sua senha ativa permanece válida.")
    db.session.commit();return jsonify(ok=True)

@app.get("/api/notifications")
@jwt_required()
def notifications():
    uid=int(get_jwt_identity());rows=Notification.query.filter_by(user_id=uid,read=False).order_by(Notification.created_at.desc()).all()
    return jsonify([{"id":x.id,"title":x.title,"message":x.message,"created_at":x.created_at.isoformat()} for x in rows])

@app.post("/api/notifications/<int:id>/read")
@jwt_required()
def notification_read(id):
    x=Notification.query.get(id)
    if not x or x.user_id!=int(get_jwt_identity()):return jsonify(error="Notificação não encontrada"),404
    x.read=True;db.session.commit();return jsonify(ok=True)

@app.get("/api/admin/approve/<token>")
def approve(token):
    t=ApprovalToken.query.filter_by(token=token,action="APPROVE").first()
    if not t or t.expires<datetime.utcnow():return "Link inválido ou expirado",400
    u=User.query.get(t.user_id);u.approved=True;db.session.delete(t);db.session.commit()
    return redirect(FRONTEND_URL+"?approved=1")

@app.get("/api/admin/reject/<token>")
def reject(token):
    t=ApprovalToken.query.filter_by(token=token,action="APPROVE").first()
    if not t or t.expires<datetime.utcnow():return "Link inválido ou expirado",400
    u=User.query.get(t.user_id);db.session.delete(u);db.session.delete(t);db.session.commit()
    return redirect(FRONTEND_URL+"?rejected=1")

@app.get("/api/dashboard")
@jwt_required()
def dashboard():
    finance=[{"kind":x.kind,"value":x.value,"date":x.created_at.isoformat()} for x in Financial.query.order_by(Financial.created_at.asc()).all()]
    top=db.session.query(Product.name,db.func.sum(SaleItem.quantity),db.func.sum(SaleItem.quantity*SaleItem.unit_price)).join(SaleItem,SaleItem.product_id==Product.id).group_by(Product.id,Product.name).order_by(db.func.sum(SaleItem.quantity).desc()).limit(5).all()
    return jsonify(sales=Sale.query.count(),customers=Customer.query.filter_by(active=True).count(),products=Product.query.filter_by(active=True).count(),
      stock=db.session.query(db.func.coalesce(db.func.sum(Product.stock),0)).filter_by(active=True).scalar(),
      revenue=db.session.query(db.func.coalesce(db.func.sum(Financial.value),0)).filter_by(kind="RECEITA").scalar(),
      expense=db.session.query(db.func.coalesce(db.func.sum(Financial.value),0)).filter_by(kind="DESPESA").scalar(),
      finance=finance,top_products=[{"name":x[0],"quantity":int(x[1] or 0),"revenue":float(x[2] or 0)} for x in top])

@app.get("/api/admin/pending")
@admin_required
def admin_pending():
    rows=User.query.filter_by(approved=False,active=True).order_by(User.created_at.desc()).all()
    return jsonify([{"id":x.id,"name":x.name,"email":x.email,"created_at":x.created_at.isoformat()} for x in rows])

@app.post("/api/admin/users/<int:id>/approve")
@admin_required
def admin_approve(id):
    u=User.query.get(id)
    if not u:return jsonify(error="Usuário não encontrado"),404
    u.approved=True;db.session.commit();return jsonify(ok=True)

@app.post("/api/admin/users/<int:id>/reject")
@admin_required
def admin_reject(id):
    u=User.query.get(id)
    if not u:return jsonify(error="Usuário não encontrado"),404
    db.session.delete(u);db.session.commit();return jsonify(ok=True)

@app.get("/api/products")
@jwt_required()
def products():
    return jsonify([{"id":x.id,"name":x.name,"code":x.code,"price":x.price,"cost":x.cost,"stock":x.stock} for x in Product.query.filter_by(active=True).all()])

@app.post("/api/products")
@jwt_required()
def product_add():
    d=request.get_json(silent=True) or {};name=(d.get("name") or "").strip()
    if not name or float(d.get("price",0))<0 or float(d.get("cost",0))<0 or int(d.get("stock",0))<0:return jsonify(error="Dados inválidos"),400
    p=Product(name=name,code=d.get("code"),price=float(d.get("price",0)),cost=float(d.get("cost",0)),stock=int(d.get("stock",0)))
    db.session.add(p);db.session.commit();return jsonify(id=p.id),201

@app.post("/api/sales")
@jwt_required()
def sale():
    d=request.get_json(silent=True) or {};customer_id=int(d.get("customer_id",0));items=d.get("items") or []
    if not items:return jsonify(error="Venda sem itens"),400
    try:
      total=0
      for i in items:
        p=Product.query.get(int(i["product_id"]))
        if not p or not p.active or int(i["quantity"])<1 or p.stock<int(i["quantity"]):raise ValueError("Estoque insuficiente")
        total+=p.price*int(i["quantity"])
      s=Sale(customer_id=customer_id,user_id=int(get_jwt_identity()),total=total);db.session.add(s);db.session.flush()
      for i in items:
        p=Product.query.get(int(i["product_id"]));q=int(i["quantity"]);db.session.add(SaleItem(sale_id=s.id,product_id=p.id,quantity=q,unit_price=p.price));p.stock-=q
      db.session.add(Financial(kind="RECEITA",value=total,description=f"Venda #{s.id}"))
      db.session.add(Account(kind="RECEBER",value=total,due=datetime.utcnow().date()+timedelta(days=30)))
      db.session.commit();return jsonify(id=s.id,total=total),201
    except Exception as e:db.session.rollback();return jsonify(error=str(e)),400

@app.post("/api/purchases")
@jwt_required()
def purchase():
    d=request.get_json(silent=True) or {};supplier_id=int(d.get("supplier_id",0));items=d.get("items") or []
    if not items:return jsonify(error="Compra sem itens"),400
    try:
      total=sum(float(i["unit_cost"])*int(i["quantity"]) for i in items)
      p=Purchase(supplier_id=supplier_id,user_id=int(get_jwt_identity()),total=total);db.session.add(p);db.session.flush()
      for i in items:
        prod=Product.query.get(int(i["product_id"]));q=int(i["quantity"]);cost=float(i["unit_cost"])
        if not prod or not prod.active or q<1 or cost<0:raise ValueError("Item inválido")
        db.session.add(PurchaseItem(purchase_id=p.id,product_id=prod.id,quantity=q,unit_cost=cost));prod.stock+=q
      db.session.add(Financial(kind="DESPESA",value=total,description=f"Compra #{p.id}"))
      db.session.add(Account(kind="PAGAR",value=total,due=datetime.utcnow().date()+timedelta(days=30)))
      db.session.commit();return jsonify(id=p.id,total=total),201
    except Exception as e:db.session.rollback();return jsonify(error=str(e)),400

@app.get("/api/finance")
@jwt_required()
def finance():return jsonify([{"id":x.id,"kind":x.kind,"value":x.value,"description":x.description,"date":x.created_at.isoformat()} for x in Financial.query.order_by(Financial.created_at.desc()).all()])

@app.get("/api/accounts")
@jwt_required()
def accounts():return jsonify([{"id":x.id,"kind":x.kind,"value":x.value,"due":x.due.isoformat(),"paid":x.paid} for x in Account.query.order_by(Account.due).all()])

@app.post("/api/accounts/<int:id>/pay")
@jwt_required()
def account_pay(id):
    x=Account.query.get(id)
    if not x:return jsonify(error="Conta não encontrada"),404
    x.paid=True;db.session.commit();return jsonify(ok=True)

@app.get("/api/customers")
@jwt_required()
def customers():return jsonify([{"id":x.id,"name":x.name,"document":x.document,"phone":x.phone} for x in Customer.query.filter_by(active=True).all()])

@app.post("/api/customers")
@jwt_required()
def customer_add():
    d=request.get_json(silent=True) or {};name=(d.get("name") or "").strip()
    if not name:return jsonify(error="Nome obrigatório"),400
    x=Customer(name=name,document=d.get("document"),phone=d.get("phone"));db.session.add(x);db.session.commit();return jsonify(id=x.id),201

@app.get("/api/suppliers")
@jwt_required()
def suppliers():return jsonify([{"id":x.id,"name":x.name,"document":x.document,"phone":x.phone} for x in Supplier.query.filter_by(active=True).all()])

@app.post("/api/suppliers")
@jwt_required()
def supplier_add():
    d=request.get_json(silent=True) or {};name=(d.get("name") or "").strip()
    if not name:return jsonify(error="Nome obrigatório"),400
    x=Supplier(name=name,document=d.get("document"),phone=d.get("phone"));db.session.add(x);db.session.commit();return jsonify(id=x.id),201

with app.app_context():
    db.create_all()
    inspector=inspect(db.engine)
    cols={c["name"] for c in inspector.get_columns("user")}
    if "is_principal_owner" not in cols:
        db.session.execute(text('ALTER TABLE "user" ADD COLUMN is_principal_owner BOOLEAN NOT NULL DEFAULT FALSE'))
    if "token_version" not in cols:
        db.session.execute(text('ALTER TABLE "user" ADD COLUMN token_version INTEGER NOT NULL DEFAULT 1'))
    db.session.commit()
    if not User.query.filter_by(role="ADMIN").first():
        admin_password=os.getenv("ADMIN_PASSWORD")
        if not admin_password:
            app.logger.warning("ADMIN_PASSWORD not configured; admin account not created")
        else:
            admin=User(name="Administrador",email=ADMIN_EMAIL,password_hash=generate_password_hash(admin_password),role="ADMIN",approved=True,is_principal_owner=(ADMIN_EMAIL.lower()==OWNER_EMAIL))
            db.session.add(admin);db.session.commit()
    owner=User.query.filter_by(email=OWNER_EMAIL).first()
    if owner:
        owner.is_principal_owner=True;owner.role="ADMIN";owner.approved=True;db.session.commit()

if __name__=="__main__":app.run(host="0.0.0.0",port=int(os.getenv("PORT","5000")))
