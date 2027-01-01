from __future__ import annotations

import sqlite3
from pathlib import Path


SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS usuarios (
 id INTEGER PRIMARY KEY AUTOINCREMENT, nome TEXT NOT NULL UNIQUE,
 senha_hash TEXT NOT NULL, salt TEXT NOT NULL, ativo INTEGER NOT NULL DEFAULT 1,
 criado_em TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS estados (
 id INTEGER PRIMARY KEY AUTOINCREMENT, nome TEXT NOT NULL UNIQUE, ativo INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS cidades (
 id INTEGER PRIMARY KEY AUTOINCREMENT, nome TEXT NOT NULL, estado_id INTEGER NOT NULL,
 ativo INTEGER NOT NULL DEFAULT 1, UNIQUE(nome,estado_id),
 FOREIGN KEY(estado_id) REFERENCES estados(id)
);
CREATE TABLE IF NOT EXISTS entidades (
 id INTEGER PRIMARY KEY AUTOINCREMENT, nome TEXT NOT NULL, tipo TEXT NOT NULL,
 documento TEXT, telefone TEXT, email TEXT, endereco TEXT, cidade_id INTEGER,
 ativo INTEGER NOT NULL DEFAULT 1,
 FOREIGN KEY(cidade_id) REFERENCES cidades(id)
);
CREATE TABLE IF NOT EXISTS categorias (
 id INTEGER PRIMARY KEY AUTOINCREMENT, descricao TEXT NOT NULL UNIQUE, ativo INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS produtos (
 id INTEGER PRIMARY KEY AUTOINCREMENT, descricao TEXT NOT NULL, codigo TEXT UNIQUE,
 preco REAL NOT NULL CHECK(preco >= 0), custo REAL NOT NULL DEFAULT 0 CHECK(custo >= 0),
 estoque INTEGER NOT NULL DEFAULT 0 CHECK(estoque >= 0), categoria_id INTEGER,
 ativo INTEGER NOT NULL DEFAULT 1,
 FOREIGN KEY(categoria_id) REFERENCES categorias(id)
);
CREATE TABLE IF NOT EXISTS fornecedores (
 id INTEGER PRIMARY KEY AUTOINCREMENT, entidade_id INTEGER NOT NULL UNIQUE,
 FOREIGN KEY(entidade_id) REFERENCES entidades(id)
);
CREATE TABLE IF NOT EXISTS clientes (
 id INTEGER PRIMARY KEY AUTOINCREMENT, entidade_id INTEGER NOT NULL UNIQUE,
 FOREIGN KEY(entidade_id) REFERENCES entidades(id)
);
CREATE TABLE IF NOT EXISTS funcionarios (
 id INTEGER PRIMARY KEY AUTOINCREMENT, entidade_id INTEGER NOT NULL UNIQUE,
 cargo TEXT, salario REAL DEFAULT 0,
 FOREIGN KEY(entidade_id) REFERENCES entidades(id)
);
CREATE TABLE IF NOT EXISTS transportadoras (
 id INTEGER PRIMARY KEY AUTOINCREMENT, entidade_id INTEGER NOT NULL UNIQUE,
 FOREIGN KEY(entidade_id) REFERENCES entidades(id)
);
CREATE TABLE IF NOT EXISTS caixa (
 id INTEGER PRIMARY KEY AUTOINCREMENT, usuario_id INTEGER NOT NULL,
 saldo REAL NOT NULL DEFAULT 0, aberto_em TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 fechado_em TEXT, FOREIGN KEY(usuario_id) REFERENCES usuarios(id)
);
CREATE TABLE IF NOT EXISTS vendas (
 id INTEGER PRIMARY KEY AUTOINCREMENT, cliente_id INTEGER NOT NULL,
 usuario_id INTEGER NOT NULL, data TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 valor_total REAL NOT NULL CHECK(valor_total >= 0), status TEXT NOT NULL DEFAULT 'CONCLUIDA',
 FOREIGN KEY(cliente_id) REFERENCES clientes(id), FOREIGN KEY(usuario_id) REFERENCES usuarios(id)
);
CREATE TABLE IF NOT EXISTS vendas_itens (
 id INTEGER PRIMARY KEY AUTOINCREMENT, venda_id INTEGER NOT NULL, produto_id INTEGER NOT NULL,
 quantidade INTEGER NOT NULL CHECK(quantidade > 0), preco_unitario REAL NOT NULL CHECK(preco_unitario >= 0),
 FOREIGN KEY(venda_id) REFERENCES vendas(id), FOREIGN KEY(produto_id) REFERENCES produtos(id)
);
CREATE TABLE IF NOT EXISTS compras (
 id INTEGER PRIMARY KEY AUTOINCREMENT, fornecedor_id INTEGER NOT NULL,
 usuario_id INTEGER NOT NULL, data TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 valor_total REAL NOT NULL CHECK(valor_total >= 0), status TEXT NOT NULL DEFAULT 'CONCLUIDA',
 FOREIGN KEY(fornecedor_id) REFERENCES fornecedores(id), FOREIGN KEY(usuario_id) REFERENCES usuarios(id)
);
CREATE TABLE IF NOT EXISTS compras_itens (
 id INTEGER PRIMARY KEY AUTOINCREMENT, compra_id INTEGER NOT NULL, produto_id INTEGER NOT NULL,
 quantidade INTEGER NOT NULL CHECK(quantidade > 0), preco_unitario REAL NOT NULL CHECK(preco_unitario >= 0),
 FOREIGN KEY(compra_id) REFERENCES compras(id), FOREIGN KEY(produto_id) REFERENCES produtos(id)
);
CREATE TABLE IF NOT EXISTS contas_receber (
 id INTEGER PRIMARY KEY AUTOINCREMENT, venda_id INTEGER NOT NULL,
 valor REAL NOT NULL CHECK(valor >= 0), vencimento TEXT NOT NULL,
 pago INTEGER NOT NULL DEFAULT 0, pago_em TEXT,
 FOREIGN KEY(venda_id) REFERENCES vendas(id)
);
CREATE TABLE IF NOT EXISTS contas_pagar (
 id INTEGER PRIMARY KEY AUTOINCREMENT, compra_id INTEGER NOT NULL,
 valor REAL NOT NULL CHECK(valor >= 0), vencimento TEXT NOT NULL,
 pago INTEGER NOT NULL DEFAULT 0, pago_em TEXT,
 FOREIGN KEY(compra_id) REFERENCES compras(id)
);
CREATE TABLE IF NOT EXISTS movimentacoes_financeiras (
 id INTEGER PRIMARY KEY AUTOINCREMENT, tipo TEXT NOT NULL CHECK(tipo IN ('RECEITA','DESPESA')),
 valor REAL NOT NULL CHECK(valor >= 0), descricao TEXT NOT NULL,
 venda_id INTEGER, compra_id INTEGER, data TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 FOREIGN KEY(venda_id) REFERENCES vendas(id), FOREIGN KEY(compra_id) REFERENCES compras(id)
);
CREATE TABLE IF NOT EXISTS fluxo_caixa (
 id INTEGER PRIMARY KEY AUTOINCREMENT, tipo TEXT NOT NULL CHECK(tipo IN ('ENTRADA','SAIDA')),
 valor REAL NOT NULL CHECK(valor >= 0), descricao TEXT NOT NULL,
 usuario_id INTEGER, data TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 FOREIGN KEY(usuario_id) REFERENCES usuarios(id)
);
CREATE TABLE IF NOT EXISTS logs_acesso (
 id INTEGER PRIMARY KEY AUTOINCREMENT, usuario_id INTEGER, evento TEXT NOT NULL,
 data TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, FOREIGN KEY(usuario_id) REFERENCES usuarios(id)
);
CREATE TABLE IF NOT EXISTS configuracoes (
 chave TEXT PRIMARY KEY, valor TEXT NOT NULL
);
"""


class Database:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    def close(self):
        self.conn.close()

