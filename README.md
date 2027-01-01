# FOX ERP - ENTERPRISE

Sistema desktop de gestão empresarial para micro e pequenas empresas, desenvolvido em Python, Tkinter e SQLite.

## Funcionalidades
- Login seguro com hash de senha (PBKDF2)
- Cadastros de usuários, clientes, fornecedores, produtos, categorias, estados e cidades
- Vendas com validação de estoque, baixa automática e receita financeira
- Compras com entrada automática de estoque e despesa financeira
- Controle de estoque e soft delete
- Contas a pagar/receber e fluxo de caixa
- Dashboard com indicadores
- Relatórios CSV e PDF
- Banco SQLite local, transações ACID e integridade referencial

## Executar
```powershell
py -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
py -m pip install -r requirements.txt
py main.py
```

Usuário inicial: `admin` / `admin123`.

## Testes
```powershell
py -m unittest discover -s tests -v
```

## Versão web no GitHub Pages

O frontend está em `docs/` e pode ser publicado em GitHub Pages usando a pasta `/docs`.
A API Flask está em `webapp/` e deve ser publicada no Render com PostgreSQL.
O frontend usa API centralizada; não usa dados locais do navegador.

## Estrutura
- `fox_erp/database.py`: schema, migrations e acesso SQLite
- `fox_erp/services.py`: regras de negócio e transações
- `fox_erp/ui.py`: interface Tkinter
- `main.py`: ponto de entrada
- `tests/`: testes unitários e integração

O banco é criado em `data/fox_erp.db`. Faça backups periódicos desse arquivo.

