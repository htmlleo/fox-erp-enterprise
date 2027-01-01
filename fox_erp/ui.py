from __future__ import annotations

import csv
import tkinter as tk
from tkinter import messagebox, ttk
from pathlib import Path
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from .database import Database
from .services import ERP


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("FOX ERP - ENTERPRISE")
        self.geometry("1100x700")
        self.erp = ERP(Database(Path("data/fox_erp.db")))
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self.login()

    def login(self):
        for w in self.winfo_children(): w.destroy()
        f = ttk.Frame(self, padding=40); f.pack(expand=True)
        ttk.Label(f, text="FOX ERP - ENTERPRISE", font=("Segoe UI",24,"bold")).grid(row=0,column=0,columnspan=2,pady=20)
        ttk.Label(f,text="Usuário").grid(row=1,column=0,sticky="w")
        user=ttk.Entry(f); user.grid(row=1,column=1,pady=5)
        ttk.Label(f,text="Senha").grid(row=2,column=0,sticky="w")
        pwd=ttk.Entry(f,show="*"); pwd.grid(row=2,column=1,pady=5)
        def go():
            if self.erp.login(user.get(),pwd.get()):
                self.main()
            else: messagebox.showerror("Acesso negado","Usuário ou senha inválidos")
        ttk.Button(f,text="Entrar",command=go).grid(row=3,column=1,pady=15)
        self.bind("<Return>",lambda e:go())

    def main(self):
        self.unbind("<Return>")
        for w in self.winfo_children(): w.destroy()
        nav=ttk.Frame(self,width=210,padding=10); nav.pack(side="left",fill="y")
        ttk.Label(nav,text="FOX ERP",font=("Segoe UI",16,"bold")).pack(pady=10)
        content=ttk.Frame(self,padding=15); content.pack(side="left",fill="both",expand=True)
        for label,fn in [("Dashboard",self.dashboard),("Clientes",lambda:self.entities("CLIENTE")),("Fornecedores",lambda:self.entities("FORNECEDOR")),
                         ("Funcionários",lambda:self.entities("FUNCIONARIO")),("Transportadoras",lambda:self.entities("TRANSPORTADORA")),
                         ("Estados/Cidades",self.locations),("Produtos",self.products),("Vendas",self.sales),("Compras",self.purchases),
                         ("Financeiro",self.finance),("Contas",self.accounts),("Relatórios",self.reports)]:
            ttk.Button(nav,text=label,command=lambda f=fn:self.show(content,f)).pack(fill="x",pady=3)
        ttk.Button(nav,text="Sair",command=self.login).pack(side="bottom",fill="x")
        self.show(content,self.dashboard)

    def show(self,parent,fn):
        for w in parent.winfo_children(): w.destroy()
        fn(parent)

    def dashboard(self,p):
        d=self.erp.dashboard()
        ttk.Label(p,text="Dashboard",font=("Segoe UI",22,"bold")).pack(anchor="w")
        cards=[("Vendas",d["vendas"]),("Clientes",d["clientes"]),("Produtos",d["produtos"]),("Estoque",d["estoque"]),
               ("Receita",f"R$ {d['receita']:,.2f}"),("Despesa",f"R$ {d['despesa']:,.2f}")]
        grid=ttk.Frame(p); grid.pack(fill="x",pady=20)
        for i,(a,b) in enumerate(cards):
            f=ttk.LabelFrame(grid,text=a,padding=15); f.grid(row=i//3,column=i%3,padx=8,pady=8,sticky="nsew")
            ttk.Label(f,text=str(b),font=("Segoe UI",18,"bold")).pack()
        for i in range(3): grid.columnconfigure(i,weight=1)
        chart=tk.Canvas(p,height=180,bg="white"); chart.pack(fill="x",pady=10)
        chart.create_text(20,20,text="Indicadores",anchor="w",font=("Segoe UI",12,"bold"))
        values=[("Receita",d["receita"],"#2ecc71"),("Despesa",d["despesa"],"#e74c3c"),("Estoque",d["estoque"],"#3498db")]
        maxv=max([v for _,v,_ in values] or [1])
        for i,(name,value,color) in enumerate(values):
            y=55+i*38; chart.create_text(20,y,text=name,anchor="w")
            chart.create_rectangle(110,y-8,110+420*value/maxv,y+8,fill=color)
            chart.create_text(540,y,text=f"{value:,.2f}",anchor="w")

    def entities(self,p,tipo):
        ttk.Label(p,text=tipo.title()+"s",font=("Segoe UI",20,"bold")).pack(anchor="w")
        cols=("id","nome","documento","telefone","email")
        tv=ttk.Treeview(p,columns=cols,show="headings")
        for c in cols: tv.heading(c,text=c.title()); tv.column(c,width=150)
        tv.pack(fill="both",expand=True)
        def load():
            for r in tv.get_children(): tv.delete(r)
            for r in self.erp.query("SELECT id,nome,documento,telefone,email FROM entidades WHERE tipo=? AND ativo=1",(tipo,)):
                tv.insert("", "end", values=[r[c] or "" for c in cols])
        def add():
            d=tk.Toplevel(self); d.title("Novo "+tipo.title()); vals={}
            for i,c in enumerate(("Nome","Documento","Telefone","E-mail","Endereço")):
                ttk.Label(d,text=c).grid(row=i,column=0,padx=5,pady=4)
                vals[c]=ttk.Entry(d,width=35); vals[c].grid(row=i,column=1,padx=5,pady=4)
            def save():
                try:
                    eid=self.erp.save_entity(tipo,vals["Nome"].get(),vals["Documento"].get(),vals["Telefone"].get(),vals["E-mail"].get(),vals["Endereço"].get())
                    table={"CLIENTE":"clientes","FORNECEDOR":"fornecedores","FUNCIONARIO":"funcionarios","TRANSPORTADORA":"transportadoras"}.get(tipo)
                    if table: self.erp.execute(f"INSERT INTO {table}(entidade_id) VALUES(?)",(eid,))
                    d.destroy(); load()
                except Exception as e: messagebox.showerror("Erro",str(e))
            ttk.Button(d,text="Salvar",command=save).grid(row=5,column=1,pady=10)
        def delete():
            sel=tv.selection()
            if not sel: return
            eid=tv.item(sel[0],"values")[0]
            if messagebox.askyesno("Excluir","Inativar este registro?"):
                self.erp.execute("UPDATE entidades SET ativo=0 WHERE id=?",(eid,))
                load()
        ttk.Button(p,text="Novo",command=add).pack(side="left",pady=5)
        ttk.Button(p,text="Inativar",command=delete).pack(side="left",pady=5)
        load()

    def locations(self,p):
        ttk.Label(p,text="Estados e Cidades",font=("Segoe UI",20,"bold")).pack(anchor="w")
        states=ttk.Treeview(p,columns=("id","nome"),show="headings"); states.heading("id",text="ID"); states.heading("nome",text="Estado")
        cities=ttk.Treeview(p,columns=("id","nome","estado"),show="headings")
        for c in ("id","nome","estado"): cities.heading(c,text=c.title())
        states.pack(side="left",fill="both",expand=True); cities.pack(side="left",fill="both",expand=True)
        def load():
            for tv in (states,cities):
                for r in tv.get_children(): tv.delete(r)
            for r in self.erp.query("SELECT id,nome FROM estados WHERE ativo=1"): states.insert("","end",values=(r["id"],r["nome"]))
            for r in self.erp.query("SELECT c.id,c.nome,e.nome estado FROM cidades c JOIN estados e ON e.id=c.estado_id WHERE c.ativo=1"):
                cities.insert("","end",values=(r["id"],r["nome"],r["estado"]))
        def add_state():
            d=tk.Toplevel(self); e=ttk.Entry(d); e.pack(padx=10,pady=10)
            def save():
                try: self.erp.execute("INSERT INTO estados(nome) VALUES(?)",(e.get().strip(),)); d.destroy(); load()
                except Exception as ex: messagebox.showerror("Erro",str(ex))
            ttk.Button(d,text="Salvar",command=save).pack()
        def add_city():
            d=tk.Toplevel(self); n=ttk.Entry(d); n.pack(padx=10,pady=5)
            state=ttk.Combobox(d,values=[r["nome"] for r in self.erp.query("SELECT nome FROM estados WHERE ativo=1")]); state.pack(padx=10,pady=5)
            def save():
                try:
                    sid=self.erp.query("SELECT id FROM estados WHERE nome=?",(state.get(),))[0]["id"]
                    self.erp.execute("INSERT INTO cidades(nome,estado_id) VALUES(?,?)",(n.get().strip(),sid)); d.destroy(); load()
                except Exception as ex: messagebox.showerror("Erro",str(ex))
            ttk.Button(d,text="Salvar",command=save).pack()
        ttk.Button(p,text="Novo Estado",command=add_state).pack(anchor="w")
        ttk.Button(p,text="Nova Cidade",command=add_city).pack(anchor="w")
        load()

    def products(self,p):
        ttk.Label(p,text="Produtos",font=("Segoe UI",20,"bold")).pack(anchor="w")
        cols=("id","descricao","codigo","preco","custo","estoque")
        tv=ttk.Treeview(p,columns=cols,show="headings")
        for c in cols: tv.heading(c,text=c.title()); tv.column(c,width=130)
        tv.pack(fill="both",expand=True)
        def load():
            for r in tv.get_children(): tv.delete(r)
            for r in self.erp.query("SELECT id,descricao,codigo,preco,custo,estoque FROM produtos WHERE ativo=1"):
                tv.insert("", "end", values=[r[c] or "" for c in cols])
        def add():
            d=tk.Toplevel(self); d.title("Novo Produto"); fields={}
            for i,c in enumerate(("Descrição","Código","Preço","Custo","Estoque")):
                ttk.Label(d,text=c).grid(row=i,column=0,padx=5,pady=4); fields[c]=ttk.Entry(d); fields[c].grid(row=i,column=1)
            def save():
                try:
                    self.erp.save_product(fields["Descrição"].get(),fields["Preço"].get(),fields["Custo"].get(),fields["Estoque"].get(),1,fields["Código"].get())
                    d.destroy(); load()
                except Exception as e: messagebox.showerror("Erro",str(e))
            ttk.Button(d,text="Salvar",command=save).grid(row=5,column=1)
        def delete():
            sel=tv.selection()
            if sel and messagebox.askyesno("Excluir","Inativar este produto?"):
                self.erp.execute("UPDATE produtos SET ativo=0 WHERE id=?",(tv.item(sel[0],"values")[0],)); load()
        ttk.Button(p,text="Novo",command=add).pack(side="left",pady=5)
        ttk.Button(p,text="Inativar",command=delete).pack(side="left",pady=5)
        load()

    def sales(self,p):
        ttk.Label(p,text="Nova Venda",font=("Segoe UI",20,"bold")).pack(anchor="w")
        clients=self.erp.query("SELECT c.id,e.nome FROM clientes c JOIN entidades e ON e.id=c.entidade_id WHERE e.ativo=1")
        prods=self.erp.query("SELECT id,descricao,preco,estoque FROM produtos WHERE ativo=1")
        cc=ttk.Combobox(p,values=[f"{r['id']} - {r['nome']}" for r in clients]); cc.pack(fill="x")
        pc=ttk.Combobox(p,values=[f"{r['id']} - {r['descricao']} (R$ {r['preco']:.2f})" for r in prods]); pc.pack(fill="x",pady=5)
        q=ttk.Entry(p); q.insert(0,"1"); q.pack()
        items=[]
        lv=ttk.Listbox(p); lv.pack(fill="both",expand=True,pady=5)
        def add():
            if not pc.get(): return
            pid=int(pc.get().split(" - ")[0]); qty=int(q.get())
            items.append((pid,qty)); lv.insert("end",f"Produto {pid} - quantidade {qty}")
        def save():
            try:
                cid=int(cc.get().split(" - ")[0]); vid=self.erp.sale(cid,items)
                messagebox.showinfo("Venda",f"Venda {vid} concluída"); items.clear(); lv.delete(0,"end")
            except Exception as e: messagebox.showerror("Erro",str(e))
        ttk.Button(p,text="Adicionar item",command=add).pack(); ttk.Button(p,text="Finalizar venda",command=save).pack(pady=5)

    def purchases(self,p):
        ttk.Label(p,text="Nova Compra",font=("Segoe UI",20,"bold")).pack(anchor="w")
        sup=self.erp.query("SELECT f.id,e.nome FROM fornecedores f JOIN entidades e ON e.id=f.entidade_id WHERE e.ativo=1")
        prods=self.erp.query("SELECT id,descricao FROM produtos WHERE ativo=1")
        sc=ttk.Combobox(p,values=[f"{r['id']} - {r['nome']}" for r in sup]); sc.pack(fill="x")
        pc=ttk.Combobox(p,values=[f"{r['id']} - {r['descricao']}" for r in prods]); pc.pack(fill="x",pady=5)
        q=ttk.Entry(p); q.insert(0,"1"); q.pack()
        cost=ttk.Entry(p); cost.insert(0,"0"); cost.pack()
        items=[]; lv=ttk.Listbox(p); lv.pack(fill="both",expand=True)
        def add():
            if pc.get(): items.append((int(pc.get().split(" - ")[0]),int(q.get()),float(cost.get()))); lv.insert("end",f"{pc.get()} - qtd {q.get()} - custo {cost.get()}")
        def save():
            try:
                fid=int(sc.get().split(" - ")[0]); cid=self.erp.purchase(fid,items)
                messagebox.showinfo("Compra",f"Compra {cid} concluída"); items.clear(); lv.delete(0,"end")
            except Exception as e: messagebox.showerror("Erro",str(e))
        ttk.Button(p,text="Adicionar item",command=add).pack(); ttk.Button(p,text="Finalizar compra",command=save).pack()

    def finance(self,p):
        ttk.Label(p,text="Financeiro",font=("Segoe UI",20,"bold")).pack(anchor="w")
        cols=("tipo","valor","descricao","data")
        tv=ttk.Treeview(p,columns=cols,show="headings")
        for c in cols: tv.heading(c,text=c.title())
        tv.pack(fill="both",expand=True)
        for r in self.erp.query("SELECT tipo,valor,descricao,data FROM movimentacoes_financeiras ORDER BY data DESC"):
            tv.insert("", "end", values=[r[c] for c in cols])

    def accounts(self,p):
        ttk.Label(p,text="Contas a Pagar / Receber",font=("Segoe UI",20,"bold")).pack(anchor="w")
        tv=ttk.Treeview(p,columns=("id","tipo","valor","vencimento","pago"),show="headings")
        for c in ("id","tipo","valor","vencimento","pago"): tv.heading(c,text=c.title())
        tv.pack(fill="both",expand=True)
        def load():
            for r in tv.get_children(): tv.delete(r)
            for r in self.erp.query("SELECT id,valor,vencimento,pago FROM contas_receber"):
                tv.insert("","end",values=(r["id"],"RECEBER",r["valor"],r["vencimento"],"SIM" if r["pago"] else "NÃO"))
            for r in self.erp.query("SELECT id,valor,vencimento,pago FROM contas_pagar"):
                tv.insert("","end",values=(r["id"],"PAGAR",r["valor"],r["vencimento"],"SIM" if r["pago"] else "NÃO"))
        def pay():
            sel=tv.selection()
            if not sel: return
            vals=tv.item(sel[0],"values"); table="contas_receber" if vals[1]=="RECEBER" else "contas_pagar"
            self.erp.execute(f"UPDATE {table} SET pago=1,pago_em=CURRENT_TIMESTAMP WHERE id=?",(vals[0],)); load()
        ttk.Button(p,text="Marcar como pago",command=pay).pack(anchor="e",pady=5); load()

    def reports(self,p):
        ttk.Label(p,text="Relatórios",font=("Segoe UI",20,"bold")).pack(anchor="w")
        def export_pdf():
            path=Path("relatorio_fox_erp.pdf"); c=canvas.Canvas(str(path),pagesize=A4)
            c.setFont("Helvetica-Bold",18); c.drawString(50,800,"FOX ERP - Relatorio Gerencial")
            y=760
            for r in self.erp.query("SELECT tipo,valor,descricao,data FROM movimentacoes_financeiras ORDER BY data DESC"):
                c.setFont("Helvetica",10); c.drawString(50,y,f"{r['data']} | {r['tipo']} | R$ {r['valor']:.2f} | {r['descricao']}")
                y-=18
            c.save(); messagebox.showinfo("Relatório",f"PDF criado: {path.resolve()}")
        def export_csv():
            path=Path("movimentacoes.csv")
            with path.open("w",newline="",encoding="utf-8-sig") as f:
                w=csv.writer(f); w.writerow(("tipo","valor","descricao","data"))
                for r in self.erp.query("SELECT tipo,valor,descricao,data FROM movimentacoes_financeiras"): w.writerow([r[c] for c in ("tipo","valor","descricao","data")])
            messagebox.showinfo("Relatório",f"CSV criado: {path.resolve()}")
        ttk.Button(p,text="Exportar movimentações PDF",command=export_pdf).pack(anchor="w",pady=5)
        ttk.Button(p,text="Exportar movimentações CSV",command=export_csv).pack(anchor="w")


def run():
    App().mainloop()
