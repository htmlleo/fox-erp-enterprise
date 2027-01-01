import os, secrets, hashlib, re
from datetime import datetime, timedelta
from flask import Flask, request, jsonify, redirect
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
from flask_jwt_extended import JWTManager, create_access_token, jwt_required, get_jwt_identity
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy import inspect, text
from io import BytesIO
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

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
class CashFlow(db.Model):
    id=db.Column(db.Integer,primary_key=True); kind=db.Column(db.String(10),nullable=False)
    value=db.Column(db.Float,nullable=False); description=db.Column(db.String(255),nullable=False)
    created_at=db.Column(db.DateTime,default=datetime.utcnow)
class Customer(db.Model):
    id=db.Column(db.Integer,primary_key=True); name=db.Column(db.String(150),nullable=False)
    document=db.Column(db.String(30),unique=True,index=True); phone=db.Column(db.String(30)); address=db.Column(db.String(255)); city_id=db.Column(db.Integer,db.ForeignKey("city.id")); active=db.Column(db.Boolean,default=True)
class Supplier(db.Model):
    id=db.Column(db.Integer,primary_key=True); name=db.Column(db.String(150),nullable=False)
    document=db.Column(db.String(30),unique=True,index=True); phone=db.Column(db.String(30)); address=db.Column(db.String(255)); city_id=db.Column(db.Integer,db.ForeignKey("city.id")); active=db.Column(db.Boolean,default=True)
class State(db.Model):
    id=db.Column(db.Integer,primary_key=True); name=db.Column(db.String(80),unique=True,nullable=False); active=db.Column(db.Boolean,default=True)
class City(db.Model):
    id=db.Column(db.Integer,primary_key=True); name=db.Column(db.String(100),nullable=False); state_id=db.Column(db.Integer,db.ForeignKey("state.id"),nullable=False)
    active=db.Column(db.Boolean,default=True)
class Category(db.Model):
    id=db.Column(db.Integer,primary_key=True); description=db.Column(db.String(120),unique=True,nullable=False); active=db.Column(db.Boolean,default=True)
class Employee(db.Model):
    id=db.Column(db.Integer,primary_key=True); name=db.Column(db.String(150),nullable=False); document=db.Column(db.String(30),unique=True,index=True)
    phone=db.Column(db.String(30)); position=db.Column(db.String(80)); active=db.Column(db.Boolean,default=True)
class Transporter(db.Model):
    id=db.Column(db.Integer,primary_key=True); name=db.Column(db.String(150),nullable=False); document=db.Column(db.String(30),unique=True,index=True)
    phone=db.Column(db.String(30)); address=db.Column(db.String(255)); active=db.Column(db.Boolean,default=True)
class Product(db.Model):
    id=db.Column(db.Integer,primary_key=True); name=db.Column(db.String(150),nullable=False)
    code=db.Column(db.String(40),unique=True); price=db.Column(db.Float,default=0); cost=db.Column(db.Float,default=0)
    stock=db.Column(db.Integer,default=0); category_id=db.Column(db.Integer,db.ForeignKey("category.id")); active=db.Column(db.Boolean,default=True)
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

def digits(value):
    return re.sub(r"\D","",value or "")

def valid_cpf(value):
    n=digits(value)
    if len(n)!=11 or len(set(n))==1:return False
    for pos in (9,10):
        total=sum(int(n[i])*(pos+1-i) for i in range(pos))
        check=(total*10)%11
        if check==10:check=0
        if check!=int(n[pos]):return False
    return True

def valid_cnpj(value):
    n=digits(value)
    if len(n)!=14 or len(set(n))==1:return False
    weights=[5,4,3,2,9,8,7,6,5,4,3,2]
    for pos,weights in ((12,weights),(13,[6]+weights)):
        total=sum(int(n[i])*weights[i] for i in range(pos))
        check=11-(total%11)
        if check>=10:check=0
        if check!=int(n[pos]):return False
    return True

def validate_document(value,kind):
    n=digits(value)
    if kind=="CPF":return valid_cpf(n)
    if kind=="CNPJ":return valid_cnpj(n)
    return valid_cpf(n) or valid_cnpj(n)

def required(*values):
    return all(str(v or "").strip() for v in values)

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
    d=request.get_json(silent=True) or {};name=(d.get("name") or "").strip();code=(d.get("code") or "").strip()
    try:
        price=float(d.get("price",""));cost=float(d.get("cost",""));stock=int(d.get("stock",""));category_id=int(d.get("category_id",0))
    except (TypeError,ValueError):return jsonify(error="Nome, categoria, preço, custo e estoque são obrigatórios"),400
    if not required(name,category_id,price,cost,stock) or price<0 or cost<0 or stock<0:return jsonify(error="Dados inválidos"),400
    if not Category.query.get(category_id):return jsonify(error="Categoria inválida"),400
    p=Product(name=name,code=code or None,price=price,cost=cost,stock=stock,category_id=category_id)
    db.session.add(p);db.session.commit();return jsonify(id=p.id),201

@app.post("/api/sales")
@jwt_required()
def sale():
    d=request.get_json(silent=True) or {};customer_id=int(d.get("customer_id",0));items=d.get("items") or []
    if not items:return jsonify(error="Venda sem itens"),400
    try:
      customer=Customer.query.get(customer_id)
      if not customer or not customer.active:raise ValueError("Cliente válido obrigatório")
      total=0;locked={}
      for i in items:
        p=db.session.query(Product).filter(Product.id==int(i["product_id"])).with_for_update().one_or_none()
        if not p or not p.active or int(i["quantity"])<1 or p.stock<int(i["quantity"]):raise ValueError("Estoque insuficiente")
        total+=p.price*int(i["quantity"]);locked[p.id]=p
      s=Sale(customer_id=customer_id,user_id=int(get_jwt_identity()),total=total);db.session.add(s);db.session.flush()
      for i in items:
        p=locked[int(i["product_id"])];q=int(i["quantity"]);db.session.add(SaleItem(sale_id=s.id,product_id=p.id,quantity=q,unit_price=p.price));p.stock-=q
      db.session.add(Financial(kind="RECEITA",value=total,description=f"Venda #{s.id}"))
      db.session.add(CashFlow(kind="ENTRADA",value=total,description=f"Venda #{s.id}"))
      db.session.add(Account(kind="RECEBER",value=total,due=datetime.utcnow().date()+timedelta(days=30)))
      db.session.commit();return jsonify(id=s.id,total=total),201
    except Exception as e:db.session.rollback();return jsonify(error=str(e)),400

@app.post("/api/purchases")
@jwt_required()
def purchase():
    d=request.get_json(silent=True) or {};supplier_id=int(d.get("supplier_id",0));items=d.get("items") or []
    if not items:return jsonify(error="Compra sem itens"),400
    try:
      supplier=Supplier.query.get(supplier_id)
      if not supplier or not supplier.active:raise ValueError("Fornecedor válido obrigatório")
      total=sum(float(i["unit_cost"])*int(i["quantity"]) for i in items);locked={}
      for i in items:
        prod=db.session.query(Product).filter(Product.id==int(i["product_id"])).with_for_update().one_or_none()
        q=int(i["quantity"]);cost=float(i["unit_cost"])
        if not prod or not prod.active or q<1 or cost<0:raise ValueError("Item inválido")
        locked[prod.id]=prod
      p=Purchase(supplier_id=supplier_id,user_id=int(get_jwt_identity()),total=total);db.session.add(p);db.session.flush()
      for i in items:
        prod=locked[int(i["product_id"])];q=int(i["quantity"]);cost=float(i["unit_cost"])
        db.session.add(PurchaseItem(purchase_id=p.id,product_id=prod.id,quantity=q,unit_cost=cost));prod.stock+=q
      db.session.add(Financial(kind="DESPESA",value=total,description=f"Compra #{p.id}"))
      db.session.add(CashFlow(kind="SAIDA",value=total,description=f"Compra #{p.id}"))
      db.session.add(Account(kind="PAGAR",value=total,due=datetime.utcnow().date()+timedelta(days=30)))
      db.session.commit();return jsonify(id=p.id,total=total),201
    except Exception as e:db.session.rollback();return jsonify(error=str(e)),400

@app.get("/api/finance")
@jwt_required()
def finance():return jsonify([{"id":x.id,"kind":x.kind,"value":x.value,"description":x.description,"date":x.created_at.isoformat()} for x in Financial.query.order_by(Financial.created_at.desc()).all()])

@app.get("/api/cash")
@jwt_required()
def cash():return jsonify([{"id":x.id,"kind":x.kind,"value":x.value,"description":x.description,"date":x.created_at.isoformat()} for x in CashFlow.query.order_by(CashFlow.created_at.desc()).all()])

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

@app.post("/api/customers/<int:id>/delete")
@jwt_required()
def customer_delete(id):
    x=Customer.query.get(id)
    if not x:return jsonify(error="Cliente não encontrado"),404
    x.active=False;db.session.commit();return jsonify(ok=True)

@app.post("/api/customers")
@jwt_required()
def customer_add():
    d=request.get_json(silent=True) or {};name=(d.get("name") or "").strip();document=(d.get("document") or "").strip();phone=(d.get("phone") or "").strip();address=(d.get("address") or "").strip();city_id=int(d.get("city_id",0) or 0)
    if not required(name,document,phone,address,city_id):return jsonify(error="Nome, documento, telefone, endereço e cidade são obrigatórios"),400
    if not validate_document(document,"CPF/CNPJ"):return jsonify(error="CPF ou CNPJ inválido"),400
    if not City.query.get(city_id):return jsonify(error="Cidade inválida"),400
    x=Customer(name=name,document=digits(document),phone=phone,address=address,city_id=city_id);db.session.add(x);db.session.commit();return jsonify(id=x.id),201

@app.get("/api/suppliers")
@jwt_required()
def suppliers():return jsonify([{"id":x.id,"name":x.name,"document":x.document,"phone":x.phone} for x in Supplier.query.filter_by(active=True).all()])

@app.post("/api/suppliers/<int:id>/delete")
@jwt_required()
def supplier_delete(id):
    x=Supplier.query.get(id)
    if not x:return jsonify(error="Fornecedor não encontrado"),404
    x.active=False;db.session.commit();return jsonify(ok=True)

@app.post("/api/suppliers")
@jwt_required()
def supplier_add():
    d=request.get_json(silent=True) or {};name=(d.get("name") or "").strip();document=(d.get("document") or "").strip();phone=(d.get("phone") or "").strip();address=(d.get("address") or "").strip();city_id=int(d.get("city_id",0) or 0)
    if not required(name,document,phone,address,city_id):return jsonify(error="Nome, CNPJ, telefone, endereço e cidade são obrigatórios"),400
    if not validate_document(document,"CNPJ"):return jsonify(error="CNPJ inválido"),400
    if not City.query.get(city_id):return jsonify(error="Cidade inválida"),400
    x=Supplier(name=name,document=digits(document),phone=phone,address=address,city_id=city_id);db.session.add(x);db.session.commit();return jsonify(id=x.id),201

@app.post("/api/products/<int:id>/delete")
@jwt_required()
def product_delete(id):
    x=Product.query.get(id)
    if not x:return jsonify(error="Produto não encontrado"),404
    x.active=False;db.session.commit();return jsonify(ok=True)

@app.post("/api/states/<int:id>/delete")
@jwt_required()
def state_delete(id):
    x=State.query.get(id)
    if not x:return jsonify(error="Estado não encontrado"),404
    x.active=False;db.session.commit();return jsonify(ok=True)
@app.post("/api/cities/<int:id>/delete")
@jwt_required()
def city_delete(id):
    x=City.query.get(id)
    if not x:return jsonify(error="Cidade não encontrada"),404
    x.active=False;db.session.commit();return jsonify(ok=True)
@app.post("/api/categories/<int:id>/delete")
@jwt_required()
def category_delete(id):
    x=Category.query.get(id)
    if not x:return jsonify(error="Categoria não encontrada"),404
    x.active=False;db.session.commit();return jsonify(ok=True)
@app.post("/api/employees/<int:id>/delete")
@jwt_required()
def employee_delete(id):
    x=Employee.query.get(id)
    if not x:return jsonify(error="Funcionário não encontrado"),404
    x.active=False;db.session.commit();return jsonify(ok=True)
@app.post("/api/transporters/<int:id>/delete")
@jwt_required()
def transporter_delete(id):
    x=Transporter.query.get(id)
    if not x:return jsonify(error="Transportadora não encontrada"),404
    x.active=False;db.session.commit();return jsonify(ok=True)

@app.get("/api/states")
@jwt_required()
def states():return jsonify([{"id":x.id,"name":x.name} for x in State.query.filter_by(active=True).order_by(State.name).all()])
@app.post("/api/states")
@jwt_required()
def state_add():
    d=request.get_json(silent=True) or {};name=(d.get("name") or "").strip()
    if not name:return jsonify(error="Nome obrigatório"),400
    x=State(name=name);db.session.add(x);db.session.commit();return jsonify(id=x.id),201

@app.get("/api/cities")
@jwt_required()
def cities():return jsonify([{"id":x.id,"name":x.name,"state_id":x.state_id,"state":State.query.get(x.state_id).name} for x in City.query.filter_by(active=True).order_by(City.name).all()])
@app.post("/api/cities")
@jwt_required()
def city_add():
    d=request.get_json(silent=True) or {};name=(d.get("name") or "").strip();state_id=int(d.get("state_id",0))
    if not required(name,state_id) or not State.query.get(state_id):return jsonify(error="Cidade e estado são obrigatórios"),400
    x=City(name=name,state_id=state_id);db.session.add(x);db.session.commit();return jsonify(id=x.id),201

@app.get("/api/categories")
@jwt_required()
def categories():return jsonify([{"id":x.id,"description":x.description} for x in Category.query.filter_by(active=True).order_by(Category.description).all()])
@app.post("/api/categories")
@jwt_required()
def category_add():
    d=request.get_json(silent=True) or {};description=(d.get("description") or "").strip()
    if not required(description):return jsonify(error="Descrição obrigatória"),400
    x=Category(description=description);db.session.add(x);db.session.commit();return jsonify(id=x.id),201

@app.get("/api/employees")
@jwt_required()
def employees():return jsonify([{"id":x.id,"name":x.name,"document":x.document,"phone":x.phone,"position":x.position} for x in Employee.query.filter_by(active=True).all()])
@app.post("/api/employees")
@jwt_required()
def employee_add():
    d=request.get_json(silent=True) or {};name=(d.get("name") or "").strip();document=(d.get("document") or "").strip();phone=(d.get("phone") or "").strip();position=(d.get("position") or "").strip()
    if not required(name,document,phone,position):return jsonify(error="Nome, CPF, telefone e cargo são obrigatórios"),400
    if not validate_document(document,"CPF"):return jsonify(error="CPF inválido"),400
    x=Employee(name=name,document=digits(document),phone=phone,position=position);db.session.add(x);db.session.commit();return jsonify(id=x.id),201

@app.get("/api/transporters")
@jwt_required()
def transporters():return jsonify([{"id":x.id,"name":x.name,"document":x.document,"phone":x.phone} for x in Transporter.query.filter_by(active=True).all()])
@app.post("/api/transporters")
@jwt_required()
def transporter_add():
    d=request.get_json(silent=True) or {};name=(d.get("name") or "").strip();document=(d.get("document") or "").strip();phone=(d.get("phone") or "").strip();address=(d.get("address") or "").strip()
    if not required(name,document,phone,address):return jsonify(error="Nome, CNPJ, telefone e endereço são obrigatórios"),400
    if not validate_document(document,"CNPJ"):return jsonify(error="CNPJ inválido"),400
    x=Transporter(name=name,document=digits(document),phone=phone,address=address);db.session.add(x);db.session.commit();return jsonify(id=x.id),201

@app.get("/api/sales")
@jwt_required()
def sales_history():
    rows=Sale.query.order_by(Sale.created_at.desc()).all()
    return jsonify([{"id":x.id,"customer_id":x.customer_id,"customer":Customer.query.get(x.customer_id).name,"total":x.total,"date":x.created_at.isoformat()} for x in rows])

@app.get("/api/purchases")
@jwt_required()
def purchases_history():
    rows=Purchase.query.order_by(Purchase.created_at.desc()).all()
    return jsonify([{"id":x.id,"supplier_id":x.supplier_id,"supplier":Supplier.query.get(x.supplier_id).name,"total":x.total,"date":x.created_at.isoformat()} for x in rows])

@app.get("/api/sales/<int:id>/pdf")
@jwt_required()
def sale_pdf(id):
    x=Sale.query.get(id)
    if not x:return jsonify(error="Venda não encontrada"),404
    customer=Customer.query.get(x.customer_id);items=SaleItem.query.filter_by(sale_id=x.id).all()
    buf=BytesIO();c=canvas.Canvas(buf,pagesize=A4);c.setFont("Helvetica-Bold",18);c.drawString(50,800,"FOX ERP - DOCUMENTO DE VENDA")
    c.setFont("Helvetica",10);c.drawString(50,775,f"Venda #{x.id} - {x.created_at.strftime('%d/%m/%Y %H:%M')}")
    c.drawString(50,755,f"Cliente: {customer.name if customer else 'Cliente inválido'}");y=720
    for i in items:
        p=Product.query.get(i.product_id);c.drawString(50,y,f"{i.quantity} x {p.name if p else 'Produto'} - R$ {i.unit_price:.2f}");y-=18
    c.setFont("Helvetica-Bold",12);c.drawString(50,y-20,f"TOTAL: R$ {x.total:.2f}");c.save();buf.seek(0)
    from flask import send_file
    return send_file(buf,mimetype="application/pdf",as_attachment=True,download_name=f"venda-{x.id}.pdf")

@app.get("/api/reports/pdf")
@jwt_required()
def report_pdf():
    kind=request.args.get("kind","financial");start=request.args.get("start","");end=request.args.get("end","");with_charts=request.args.get("charts","1")=="1"
    buf=BytesIO();c=canvas.Canvas(buf,pagesize=A4);w,h=A4
    c.setFillColorRGB(.04,.08,.12);c.rect(0,h-110,w,110,fill=1,stroke=0)
    c.setFillColorRGB(.05,.65,.92);c.setFont("Helvetica-Bold",24);c.drawString(50,h-55,"FOX ERP")
    c.setFillColorRGB(1,1,1);c.setFont("Helvetica-Bold",16);c.drawString(50,h-82,"RELATORIO GERENCIAL")
    c.setFont("Helvetica",9);c.drawRightString(w-50,h-55,f"Gerado em {datetime.utcnow().strftime('%d/%m/%Y %H:%M')}")
    c.setFillColorRGB(.1,.1,.1);c.setFont("Helvetica-Bold",12);c.drawString(50,h-145,"Resumo do periodo")
    start_dt=datetime.fromisoformat(start) if start else None
    end_dt=datetime.fromisoformat(end)+timedelta(days=1) if end else None
    finance_query=Financial.query
    if start_dt:finance_query=finance_query.filter(Financial.created_at>=start_dt)
    if end_dt:finance_query=finance_query.filter(Financial.created_at<end_dt)
    finance_rows=finance_query.all()
    revenue=sum(x.value for x in finance_rows if x.kind=="RECEITA")
    expense=sum(x.value for x in finance_rows if x.kind=="DESPESA")
    sales_query=Sale.query
    if start_dt:sales_query=sales_query.filter(Sale.created_at>=start_dt)
    if end_dt:sales_query=sales_query.filter(Sale.created_at<end_dt)
    cards=[("Receita",revenue,(.05,.65,.92)),("Despesa",expense,(.94,.27,.27)),("Saldo",revenue-expense,(.13,.77,.37)),("Vendas",sales_query.count(),(.60,.35,.71))]
    x=50
    for label,value,color in cards:
        c.setFillColorRGB(*color);c.roundRect(x,h-225,112,55,6,fill=1,stroke=0);c.setFillColorRGB(1,1,1);c.setFont("Helvetica-Bold",8);c.drawString(x+10,h-185,label.upper());c.setFont("Helvetica-Bold",13);c.drawString(x+10,h-205,f"R$ {value:,.2f}" if label!="Vendas" else str(value));x+=126
    y=h-270
    if with_charts:
        c.setFillColorRGB(.05,.65,.92);c.setFont("Helvetica-Bold",12);c.drawString(50,y,"Distribuição financeira")
        total=revenue+expense or 1;cx,cy=120,y-90
        c.setFillColorRGB(.05,.65,.92);c.wedge(cx-55,cy-55,cx+55,cy+55,0,360*revenue/total,fill=1,stroke=0)
        c.setFillColorRGB(.94,.27,.27);c.wedge(cx-55,cy-55,cx+55,cy+55,360*revenue/total,360,fill=1,stroke=0)
        c.setFillColorRGB(1,1,1);c.circle(cx,cy,32,fill=1,stroke=0)
        c.setFillColorRGB(.1,.1,.1);c.setFont("Helvetica-Bold",10);c.drawCentredString(cx,cy-3,"RESULTADO")
        c.setFont("Helvetica",9);c.drawString(205,y-55,f"Receita: R$ {revenue:,.2f}");c.drawString(205,y-75,f"Despesa: R$ {expense:,.2f}");c.drawString(205,y-95,f"Saldo: R$ {revenue-expense:,.2f}")
        y-=170
    c.setFillColorRGB(.1,.1,.1);c.setFont("Helvetica-Bold",12);c.drawString(50,y,"Detalhamento")
    y-=24;c.setFont("Helvetica",8)
    rows=[]
    if kind=="financial":rows=[(x.created_at.strftime("%d/%m/%Y"),x.kind,f"R$ {x.value:.2f}",x.description) for x in finance_query.order_by(Financial.created_at.desc()).all()]
    elif kind=="customers":rows=[(x.name,x.document or "—",x.phone or "—",x.address or "—") for x in Customer.query.filter_by(active=True).all()]
    elif kind=="products":rows=[(x.name,x.code or "—",f"R$ {x.price:.2f}",str(x.stock)) for x in Product.query.filter_by(active=True).all()]
    elif kind=="sales":
        q=Sale.query
        if start_dt:q=q.filter(Sale.created_at>=start_dt)
        if end_dt:q=q.filter(Sale.created_at<end_dt)
        rows=[(str(x.id),Customer.query.get(x.customer_id).name,f"R$ {x.total:.2f}",x.created_at.strftime("%d/%m/%Y")) for x in q.order_by(Sale.created_at.desc()).all()]
    elif kind=="purchases":
        q=Purchase.query
        if start_dt:q=q.filter(Purchase.created_at>=start_dt)
        if end_dt:q=q.filter(Purchase.created_at<end_dt)
        rows=[(str(x.id),Supplier.query.get(x.supplier_id).name,f"R$ {x.total:.2f}",x.created_at.strftime("%d/%m/%Y")) for x in q.order_by(Purchase.created_at.desc()).all()]
    elif kind=="accounts":
        q=Account.query
        if start_dt:q=q.filter(Account.due>=start_dt.date())
        if end_dt:q=q.filter(Account.due<end_dt.date())
        rows=[(x.kind,f"R$ {x.value:.2f}",x.due.isoformat(),"Pago" if x.paid else "Pendente") for x in q.order_by(Account.due).all()]
    elif kind=="cash":
        q=CashFlow.query
        if start_dt:q=q.filter(CashFlow.created_at>=start_dt)
        if end_dt:q=q.filter(CashFlow.created_at<end_dt)
        rows=[(x.created_at.strftime("%d/%m/%Y"),x.kind,f"R$ {x.value:.2f}",x.description) for x in q.order_by(CashFlow.created_at.desc()).all()]
    headers={"financial":("Data","Tipo","Valor","Descrição"),"customers":("Cliente","Documento","Telefone","Endereço"),"products":("Produto","Código","Preço","Estoque"),"sales":("Venda","Cliente","Total","Data"),"purchases":("Compra","Fornecedor","Total","Data"),"accounts":("Tipo","Valor","Vencimento","Status"),"cash":("Data","Tipo","Valor","Descrição")}[kind]
    widths=[90,95,95,260];cx=[50]
    for wdt in widths[:-1]:cx.append(cx[-1]+wdt)
    c.setFillColorRGB(.05,.65,.92);c.rect(50,y-18,540,18,fill=1,stroke=0)
    c.setFillColorRGB(1,1,1);c.setFont("Helvetica-Bold",8)
    for i,hdr in enumerate(headers):c.drawString(cx[i]+5,y-13,hdr)
    y-=22;c.setFillColorRGB(.1,.1,.1);c.setFont("Helvetica",8)
    for row in rows[:40]:
        if y<60:c.showPage();y=h-60
        c.drawString(cx[0]+5,y,str(row[0])[:24]);c.drawString(cx[1]+5,y,str(row[1])[:24]);c.drawString(cx[2]+5,y,str(row[2])[:24]);c.drawString(cx[3]+5,y,str(row[3])[:46]);y-=16
    c.setFillColorRGB(.4,.4,.4);c.setFont("Helvetica",8);c.drawRightString(w-50,35,"FOX ERP - Enterprise | Relatório gerencial")
    c.save();buf.seek(0)
    from flask import send_file
    return send_file(buf,mimetype="application/pdf",as_attachment=True,download_name="relatorio-fox-erp.pdf")

with app.app_context():
    db.create_all()
    inspector=inspect(db.engine)
    cols={c["name"] for c in inspector.get_columns("user")}
    if "is_principal_owner" not in cols:
        db.session.execute(text('ALTER TABLE "user" ADD COLUMN is_principal_owner BOOLEAN NOT NULL DEFAULT FALSE'))
    if "token_version" not in cols:
        db.session.execute(text('ALTER TABLE "user" ADD COLUMN token_version INTEGER NOT NULL DEFAULT 1'))
    product_cols={c["name"] for c in inspect(db.engine).get_columns("product")}
    if "category_id" not in product_cols:
        db.session.execute(text('ALTER TABLE product ADD COLUMN category_id INTEGER REFERENCES category(id)'))
    customer_cols={c["name"] for c in inspect(db.engine).get_columns("customer")}
    if "city_id" not in customer_cols:
        db.session.execute(text('ALTER TABLE customer ADD COLUMN city_id INTEGER REFERENCES city(id)'))
    if "address" not in customer_cols:
        db.session.execute(text('ALTER TABLE customer ADD COLUMN address VARCHAR(255)'))
    supplier_cols={c["name"] for c in inspect(db.engine).get_columns("supplier")}
    if "city_id" not in supplier_cols:
        db.session.execute(text('ALTER TABLE supplier ADD COLUMN city_id INTEGER REFERENCES city(id)'))
    if "address" not in supplier_cols:
        db.session.execute(text('ALTER TABLE supplier ADD COLUMN address VARCHAR(255)'))
    transporter_cols={c["name"] for c in inspect(db.engine).get_columns("transporter")}
    if "address" not in transporter_cols:
        db.session.execute(text('ALTER TABLE transporter ADD COLUMN address VARCHAR(255)'))
    db.session.execute(text('CREATE UNIQUE INDEX IF NOT EXISTS uq_customer_document ON customer(document)'))
    db.session.execute(text('CREATE UNIQUE INDEX IF NOT EXISTS uq_supplier_document ON supplier(document)'))
    db.session.execute(text('CREATE UNIQUE INDEX IF NOT EXISTS uq_employee_document ON employee(document)'))
    db.session.execute(text('CREATE UNIQUE INDEX IF NOT EXISTS uq_transporter_document ON transporter(document)'))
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
