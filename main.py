import tkinter as tk
from tkinter import messagebox
from prijava import prijava
from dozvole import ima_dozvolu,proveri_dozvolu,odjavi_korisnika
from proizvodi import otvori_proizvode
from dobavljaci import otvori_dobavljace
from zahtevi import otvori_zahteve
from ponude import otvori_ponude
from budzet import otvori_budzet
from agent import otvori_agenta
from odobravanje import otvori_odobravanje
from porudzbenice import otvori_porudzbenice
from evidencija import otvori_evidenciju
from korisnici import otvori_korisnike
from evaluacija import otvori_evaluaciju

def glavni_meni(ime,uloga):
    p=tk.Tk();p.title("Informacioni sistem za nabavku");p.geometry("400x680")
    p.report_callback_exception=lambda tip,e,tb: messagebox.showerror("Greska",str(e),parent=p)
    odjavljen=False
    tk.Label(p,text="SISTEM ZA NABAVKU",font=("Arial",16,"bold")).pack(pady=15)
    tk.Label(p,text=f"Korisnik: {ime} | Uloga: {uloga}").pack(pady=5)
    def pokreni(d,fn):
        if proveri_dozvolu(d):
            try:fn()
            except Exception as e:messagebox.showerror("Greska",str(e),parent=p)
    for naziv,d,fn in [
        ("Proizvodi","proizvodi",otvori_proizvode),("Dobavljaci","dobavljaci",otvori_dobavljace),
        ("Zahtevi za nabavku","zahtevi",otvori_zahteve),("Ponude","ponude",otvori_ponude),
        ("Budzet","budzet",otvori_budzet),("AI preporuka","agent",otvori_agenta),
        ("Odobravanje zahteva","odobravanje",otvori_odobravanje),("Porudzbenice","porudzbenice",otvori_porudzbenice),
        ("Evidencija agenta","evidencija",otvori_evidenciju),("Korisnici","korisnici",otvori_korisnike),
        ("Evaluacija AI agenta","evaluacija",otvori_evaluaciju)]:
        if ima_dozvolu(d):tk.Button(p,text=naziv,width=28,command=lambda d=d,fn=fn:pokreni(d,fn)).pack(pady=4)
    def zavrsi(ponovo):
        nonlocal odjavljen
        odjavljen=ponovo
        odjavi_korisnika();p.destroy()
    tk.Button(p,text="Odjavi se",width=25,command=lambda:zavrsi(True)).pack(pady=10)
    tk.Button(p,text="Izlaz",width=25,command=lambda:zavrsi(False)).pack()
    p.protocol("WM_DELETE_WINDOW",lambda:zavrsi(False))
    p.mainloop()
    return odjavljen

if __name__=="__main__":
    while True:
        korisnik=prijava()
        if not korisnik or not glavni_meni(*korisnik):break
