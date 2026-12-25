import tkinter as tk
from tkinter import ttk,messagebox
from alati import lista_korisnika,kreiraj_korisnika,promeni_korisnika
from pravila import DOZVOLE
from dozvole import proveri_dozvolu
def otvori_korisnike():
    if not proveri_dozvolu("korisnici"):return
    p=tk.Toplevel();p.title("Korisnici");p.geometry("620x500")
    tk.Label(p,text="Korisnicko ime").pack();ime=tk.Entry(p);ime.pack()
    tk.Label(p,text="Lozinka (za novog korisnika ili reset)").pack();loz=tk.Entry(p,show="*");loz.pack()
    tk.Label(p,text="Uloga").pack();uloga=ttk.Combobox(p,values=list(DOZVOLE),state="readonly");uloga.pack()
    aktivan=tk.IntVar(value=1);tk.Checkbutton(p,text="Aktivan nalog",variable=aktivan).pack()
    lista=tk.Listbox(p,width=80);redovi=[]
    def prikazi():
        redovi[:]=lista_korisnika();lista.delete(0,tk.END)
        for r in redovi:lista.insert(tk.END,f"{r[0]} | {r[1]} | {r[2]} | {'Aktivan' if r[3] else 'Neaktivan'}")
    def izaberi(event=None):
        izbor=lista.curselection()
        if izbor:
            r=redovi[izbor[0]];ime.delete(0,tk.END);ime.insert(0,r[1]);uloga.set(r[2]);aktivan.set(r[3]);loz.delete(0,tk.END)
    def sacuvaj(novi):
        try:
            if novi:kreiraj_korisnika(ime.get(),loz.get(),uloga.get())
            else:
                izbor=lista.curselection()
                if not izbor:raise ValueError("Izaberite korisnika.")
                promeni_korisnika(redovi[izbor[0]][0],uloga.get(),aktivan.get(),loz.get() or None)
            prikazi();loz.delete(0,tk.END)
            messagebox.showinfo("Uspeh","Podaci su sacuvani.",parent=p)
        except Exception as e:messagebox.showerror("Greska",str(e),parent=p)
    tk.Button(p,text="Dodaj korisnika",command=lambda:sacuvaj(True)).pack(pady=5)
    tk.Button(p,text="Sacuvaj ulogu/status/lozinku izabranog",command=lambda:sacuvaj(False)).pack(pady=5)
    lista.pack(fill="both",expand=True,padx=10,pady=10);lista.bind("<<ListboxSelect>>",izaberi);prikazi()
