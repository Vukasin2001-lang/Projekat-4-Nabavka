from tkinter import messagebox
from klijent import korisnik, odjavi

def aktivni_korisnik():
    k=korisnik()
    return k["ime"] if k else None
def aktivna_uloga():
    k=korisnik()
    return k["uloga"] if k else None
def ima_dozvolu(funkcija):
    k=korisnik()
    return bool(k and funkcija in k["dozvole"])
def proveri_dozvolu(funkcija):
    if not ima_dozvolu(funkcija):
        messagebox.showerror("Pristup odbijen","Nemate dozvolu za ovu funkciju.")
        return False
    return True
def odjavi_korisnika(): odjavi()
