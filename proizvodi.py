import tkinter as tk
from tkinter import messagebox
from alati import lista_proizvoda, dodaj_proizvod
from dozvole import proveri_dozvolu

def otvori_proizvode():
    if not proveri_dozvolu("proizvodi"): return
    p=tk.Toplevel(); p.title("Proizvodi"); p.geometry("420x450")
    tk.Label(p,text="Naziv proizvoda").pack(); naziv=tk.Entry(p); naziv.pack()
    tk.Label(p,text="Kolicina").pack(); kolicina=tk.Entry(p); kolicina.pack()
    lista=tk.Listbox(p,width=50)
    def prikazi():
        lista.delete(0,tk.END)
        for red in lista_proizvoda(): lista.insert(tk.END,tuple(red))
    def dodaj():
        try: dodaj_proizvod(naziv.get(),int(kolicina.get())); prikazi()
        except Exception as e: messagebox.showerror("Greska",str(e),parent=p); return
        naziv.delete(0,tk.END); kolicina.delete(0,tk.END)
        messagebox.showinfo("Uspeh","Proizvod je dodat.",parent=p)
    tk.Button(p,text="Dodaj proizvod",command=dodaj).pack(pady=10)
    lista.pack(fill="both",expand=True,padx=10,pady=10); prikazi()
