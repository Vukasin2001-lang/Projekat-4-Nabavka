import tkinter as tk
from tkinter import messagebox
from alati import proveri_budzet,promeni_budzet
from dozvole import proveri_dozvolu
def otvori_budzet():
    if not proveri_dozvolu("budzet"):return
    p=tk.Toplevel();p.title("Budzet");p.geometry("400x250")
    prikaz=tk.Label(p,text="");prikaz.pack(pady=20)
    tk.Label(p,text="Novi iznos budzeta").pack()
    unos=tk.Entry(p);unos.pack()
    def prikazi():prikaz.config(text=f"Raspolozivi budzet: {proveri_budzet():.2f} RSD")
    def sacuvaj():
        try:promeni_budzet(float(unos.get().replace(",",".")));prikazi()
        except Exception as e:messagebox.showerror("Greska",str(e),parent=p);return
        unos.delete(0,tk.END);messagebox.showinfo("Uspeh","Budzet je promenjen.",parent=p)
    tk.Button(p,text="Sacuvaj budzet",command=sacuvaj).pack(pady=15);prikazi()
