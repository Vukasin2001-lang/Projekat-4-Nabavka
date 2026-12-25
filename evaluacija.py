import tkinter as tk
from tkinter import ttk
from alati import lista_metrika
from dozvole import proveri_dozvolu
def otvori_evaluaciju():
    if not proveri_dozvolu("evaluacija"):return
    p=tk.Toplevel();p.title("Evaluacija AI agenta");p.geometry("1000x550")
    info=tk.Label(p,text="",justify="left");info.pack(pady=10)
    tabela=ttk.Treeview(p,columns=("id","z","k","ishod","vreme","pozivi","uspesni","nepotrebni","greske","datum"),show="headings")
    nazivi=["ID","Zahtev","Korisnik","Ishod","Sekunde","Pozivi","Uspesni","Nepotrebni","Greske","Datum"]
    for k,n,w in zip(tabela["columns"],nazivi,[40,60,95,180,75,65,65,80,60,150]):
        tabela.heading(k,text=n);tabela.column(k,width=w)
    def prikazi():
        r=lista_metrika();n=len(r);ai=sum(x[3].startswith("AI -") for x in r)
        prosek=sum(x[4] for x in r)/n if n else 0
        pozivi=sum(x[5] for x in r);uspesni=sum(x[6] for x in r)
        info.config(text=f"Broj izvrsavanja: {n} | AI zavrsena obrada: {ai} | Uspesnost: {100*ai/n if n else 0:.1f}%\n"
                         f"Prosecno vreme: {prosek:.2f} s | Ispravni jedinstveni pozivi: {uspesni}/{pozivi} | Nepotrebni: {sum(x[7] for x in r)}")
        tabela.delete(*tabela.get_children())
        for x in r:tabela.insert("",tk.END,values=x)
    tk.Button(p,text="Osvezi",command=prikazi).pack(pady=5)
    tabela.pack(fill="both",expand=True,padx=10,pady=10);prikazi()
