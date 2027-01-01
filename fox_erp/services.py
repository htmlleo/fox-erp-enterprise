from __future__ import annotations

import hashlib
import secrets
from datetime import date, timedelta
from .database import Database


def hash_password(password: str, salt: str | None = None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 120000).hex()
    return digest, salt


class ERP:
    def __init__(self, db: Database):
        self.db = db
        self.user_id = None
        self.seed()

    def seed(self):
        c = self.db.conn
        if not c.execute("SELECT 1 FROM usuarios WHERE nome='admin'").fetchone():
            digest, salt = hash_password("admin123")
            c.execute("INSERT INTO usuarios(nome,senha_hash,salt) VALUES(?,?,?)", ("admin", digest, salt))
        c.execute("INSERT OR IGNORE INTO categorias(descricao) VALUES('Geral')")
        c.execute("INSERT OR IGNORE INTO configuracoes(chave,valor) VALUES('empresa','FOX ERP - ENTERPRISE')")
        c.commit()

    def login(self, nome: str, senha: str):
        row = self.db.conn.execute("SELECT * FROM usuarios WHERE nome=? AND ativo=1", (nome.strip(),)).fetchone()
        if not row:
            return False
        digest, _ = hash_password(senha, row["salt"])
        if digest != row["senha_hash"]:
            return False
        self.user_id = row["id"]
        self.db.conn.execute("INSERT INTO logs_acesso(usuario_id,evento) VALUES(?,?)", (row["id"], "LOGIN"))
        self.db.conn.commit()
        return True

    def query(self, sql, params=()):
        return [dict(r) for r in self.db.conn.execute(sql, params).fetchall()]

    def execute(self, sql, params=()):
        cur = self.db.conn.execute(sql, params)
        self.db.conn.commit()
        return cur.lastrowid

    def save_entity(self, tipo, nome, documento="", telefone="", email="", endereco="", cidade_id=None, id=None):
        if not nome.strip():
            raise ValueError("Nome obrigatório")
        if id:
            self.execute("UPDATE entidades SET nome=?,tipo=?,documento=?,telefone=?,email=?,endereco=?,cidade_id=? WHERE id=?", (nome.strip(), tipo, documento, telefone, email, endereco, cidade_id or None, id))
            return id
        return self.execute("INSERT INTO entidades(nome,tipo,documento,telefone,email,endereco,cidade_id) VALUES(?,?,?,?,?,?,?)", (nome.strip(), tipo, documento, telefone, email, endereco, cidade_id or None))

    def save_product(self, descricao, preco, custo, estoque, categoria_id, codigo="", id=None):
        if not descricao.strip() or float(preco) < 0 or float(custo) < 0 or int(estoque) < 0:
            raise ValueError("Dados inválidos")
        params = (descricao.strip(), codigo or None, float(preco), float(custo), int(estoque), categoria_id or None)
        if id:
            self.execute("UPDATE produtos SET descricao=?,codigo=?,preco=?,custo=?,estoque=?,categoria_id=? WHERE id=?", params + (id,))
            return id
        return self.execute("INSERT INTO produtos(descricao,codigo,preco,custo,estoque,categoria_id) VALUES(?,?,?,?,?,?)", params)

    def sale(self, cliente_id, items):
        if not items:
            raise ValueError("Venda sem itens")
        c = self.db.conn
        try:
            c.execute("BEGIN")
            total = 0
            for p, q in items:
                row = c.execute("SELECT descricao,preco,estoque,ativo FROM produtos WHERE id=?", (p,)).fetchone()
                if not row or not row["ativo"] or row["estoque"] < q:
                    raise ValueError(f"Estoque insuficiente: {row['descricao'] if row else p}")
                total += row["preco"] * q
            venda = c.execute("INSERT INTO vendas(cliente_id,usuario_id,valor_total) VALUES(?,?,?)", (cliente_id, self.user_id, total)).lastrowid
            for p, q in items:
                price = c.execute("SELECT preco FROM produtos WHERE id=?", (p,)).fetchone()["preco"]
                c.execute("INSERT INTO vendas_itens(venda_id,produto_id,quantidade,preco_unitario) VALUES(?,?,?,?)", (venda, p, q, price))
                c.execute("UPDATE produtos SET estoque=estoque-? WHERE id=?", (q, p))
            c.execute("INSERT INTO movimentacoes_financeiras(tipo,valor,descricao,venda_id) VALUES('RECEITA',?, 'Venda', ?)", (total, venda))
            c.execute("INSERT INTO contas_receber(venda_id,valor,vencimento) VALUES(?,?,?)", (venda, total, (date.today()+timedelta(days=30)).isoformat()))
            c.execute("INSERT INTO fluxo_caixa(tipo,valor,descricao,usuario_id) VALUES('ENTRADA',?,'Venda',?)", (total, self.user_id))
            c.commit()
            return venda
        except Exception:
            c.rollback()
            raise

    def purchase(self, fornecedor_id, items):
        if not items:
            raise ValueError("Compra sem itens")
        c = self.db.conn
        try:
            c.execute("BEGIN")
            total = 0
            for p, q, cost in items:
                if not c.execute("SELECT 1 FROM produtos WHERE id=? AND ativo=1", (p,)).fetchone():
                    raise ValueError("Produto inválido")
                total += cost * q
            compra = c.execute("INSERT INTO compras(fornecedor_id,usuario_id,valor_total) VALUES(?,?,?)", (fornecedor_id, self.user_id, total)).lastrowid
            for p, q, cost in items:
                c.execute("INSERT INTO compras_itens(compra_id,produto_id,quantidade,preco_unitario) VALUES(?,?,?,?)", (compra, p, q, cost))
                c.execute("UPDATE produtos SET estoque=estoque+? WHERE id=?", (q, p))
            c.execute("INSERT INTO movimentacoes_financeiras(tipo,valor,descricao,compra_id) VALUES('DESPESA',?, 'Compra', ?)", (total, compra))
            c.execute("INSERT INTO contas_pagar(compra_id,valor,vencimento) VALUES(?,?,?)", (compra, total, (date.today()+timedelta(days=30)).isoformat()))
            c.execute("INSERT INTO fluxo_caixa(tipo,valor,descricao,usuario_id) VALUES('SAIDA',?,'Compra',?)", (total, self.user_id))
            c.commit()
            return compra
        except Exception:
            c.rollback()
            raise

    def dashboard(self):
        q = lambda s: self.db.conn.execute(s).fetchone()[0] or 0
        return {"vendas": q("SELECT COUNT(*) FROM vendas"), "clientes": q("SELECT COUNT(*) FROM clientes"),
                "produtos": q("SELECT COUNT(*) FROM produtos WHERE ativo=1"), "estoque": q("SELECT SUM(estoque) FROM produtos WHERE ativo=1"),
                "receita": q("SELECT SUM(valor) FROM movimentacoes_financeiras WHERE tipo='RECEITA'"),
                "despesa": q("SELECT SUM(valor) FROM movimentacoes_financeiras WHERE tipo='DESPESA'")}

