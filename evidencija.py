import tkinter as tk
from tkinter import ttk,messagebox
from alati import lista_evidencije,lista_predloga
from dozvole import proveri_dozvolu
def otvori_evidenciju():
    if not proveri_dozvolu("evidencija"):return
    p=tk.Toplevel();p.title("Evidencija agenta");p.geometry("1050x550")
    tabela=ttk.Treeview(p,columns=("id","zahtev","aktivnost","rezultat","datum"),show="headings")
    for k,tekst,w in [("id","ID",45),("zahtev","Zahtev",65),("aktivnost","Aktivnost",180),("rezultat","Rezultat",550),("datum","Datum",150)]:
        tabela.heading(k,text=tekst);tabela.column(k,width=w)
    detalji=tk.Text(p,height=10,wrap="word")
    def prikazi():
        tabela.delete(*tabela.get_children())
        for r in lista_evidencije():tabela.insert("",tk.END,values=r)
    def izbor(event=None):
        iz=tabela.selection()
        if iz:
            detalji.delete("1.0",tk.END);detalji.insert(tk.END,tabela.item(iz[0],"values")[3])
    def verzije():
        iz=tabela.selection()
        if not iz:return
        try:r=lista_predloga(int(tabela.item(iz[0],"values")[1]))
        except Exception as e:messagebox.showerror("Greska",str(e),parent=p);return
        detalji.delete("1.0",tk.END)
        for id,v,zv,pon,cena,rok,ocena,izvor,datum in r:
            detalji.insert(tk.END,f"ID {id} | Predlog v{v} | Zahtev v{zv} | Ponuda {pon} | {cena:.2f} RSD | {rok} dana | {ocena:.2f}/100 | {izvor} | {datum}\n")
        if not r:detalji.insert(tk.END,"Nema sacuvanih verzija predloga.")
    f=tk.Frame(p);f.pack(pady=5)
    tk.Button(f,text="Osvezi",command=prikazi).pack(side="left",padx=5)
    tk.Button(f,text="Verzije predloga izabranog zahteva",command=verzije).pack(side="left",padx=5)
    tabela.pack(fill="both",expand=True,padx=10,pady=5);tabela.bind("<<TreeviewSelect>>",izbor)
    detalji.pack(fill="both",expand=True,padx=10,pady=5);prikazi()
