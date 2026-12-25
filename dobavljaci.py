import tkinter as tk
from tkinter import messagebox
from alati import lista_dobavljaca, dodaj_dobavljaca
from dozvole import proveri_dozvolu
def otvori_dobavljace():
    if not proveri_dozvolu("dobavljaci"): return
    p=tk.Toplevel();p.title("Dobavljaci");p.geometry("600x450")
    polja=[]
    for naziv in ("Naziv dobavljaca","Telefon","Email"):
        tk.Label(p,text=naziv).pack();e=tk.Entry(p,width=40);e.pack();polja.append(e)
    lista=tk.Listbox(p,width=80)
    def prikazi():
        lista.delete(0,tk.END)
        for r in lista_dobavljaca(): lista.insert(tk.END,tuple(r))
    def dodaj():
        try: dodaj_dobavljaca(*(e.get() for e in polja));prikazi()
        except Exception as e: messagebox.showerror("Greska",str(e),parent=p);return
        for e in polja:e.delete(0,tk.END)
        messagebox.showinfo("Uspeh","Dobavljac je dodat.",parent=p)
    tk.Button(p,text="Dodaj dobavljaca",command=dodaj).pack(pady=10)
    lista.pack(fill="both",expand=True,padx=10,pady=10);prikazi()
