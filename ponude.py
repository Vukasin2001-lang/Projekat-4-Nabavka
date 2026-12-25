import tkinter as tk
from tkinter import ttk, messagebox

from dozvole import proveri_dozvolu
from alati import lista_dobavljaca, lista_ponuda, izmeni_ponudu, lista_zahteva, oznaka_zahteva, prikaz_stavki, dodaj_ponudu, nedostaci_zahteva

def otvori_ponude():
    if not proveri_dozvolu("ponude"):
        return

    prozor = tk.Toplevel()
    prozor.title("Ponude dobavljaca")
    prozor.geometry("750x600")
    tk.Label(prozor, text="Izaberite zahtev").pack(pady=5)
    zahtev = ttk.Combobox(prozor, state="readonly", width=75)
    zahtev.pack()
    info = tk.Label(prozor, text="", wraplength=700, justify="left")
    info.pack(pady=5)

    tk.Label(prozor, text="Izaberite dobavljaca").pack()
    dobavljac = ttk.Combobox(prozor, state="readonly", width=55)
    dobavljac.pack()
    tk.Label(prozor, text="Ukupna cena za SVE stavke zahteva (RSD)").pack(pady=(8, 0))
    cena = tk.Entry(prozor)
    cena.pack()
    tk.Label(prozor, text="Rok isporuke svih stavki (dani)").pack()
    rok = tk.Entry(prozor)
    rok.pack()

    potvrda = tk.BooleanVar(value=False)
    tk.Checkbutton(prozor, text="Ponuda obuhvata sve stavke i trazene kolicine.",
                   variable=potvrda).pack(pady=5)

    zahtevi = []
    dobavljaci = []
    redovi_ponuda = []
    lista = tk.Listbox(prozor, width=95)

    def promena(event=None):
        potvrda.set(False)
        i = zahtev.current()
        info.config(text=prikaz_stavki(zahtevi[i]) if i >= 0 else "")

    def prikazi():
        if not proveri_dozvolu("ponude"):
            return
        zahtevi[:] = [z for z in lista_zahteva("Na cekanju") if not nedostaci_zahteva(z)]
        dobavljaci[:] = lista_dobavljaca()
        podaci = lista_ponuda()
        redovi_ponuda[:] = podaci
        zahtev["values"] = [oznaka_zahteva(z) for z in zahtevi]
        dobavljac["values"] = [f"{d[0]} - {d[1]}" for d in dobavljaci]
        zahtev.set("")
        dobavljac.set("")
        promena()
        lista.delete(0, tk.END)
        for p in podaci:
            lista.insert(tk.END, f"ID {p[0]} | Zahtev {p[1]} v{p[5]} | {p[2]} | {p[3]:.2f} RSD | {p[4]} dana | " + ("Aktuelna" if p[6] else "Stara"))

    def dodaj():
        if not proveri_dozvolu("ponude"):
            return
        if zahtev.current() < 0 or dobavljac.current() < 0:
            messagebox.showerror("Greska", "Izaberite zahtev i dobavljaca.", parent=prozor)
            return
        if not potvrda.get():
            messagebox.showerror("Greska", "Potvrdite da ponuda obuhvata sve stavke.", parent=prozor)
            return
        try:
            iznos = round(float(cena.get().replace(",", ".")), 2)
            dani = int(rok.get())
            p = dodaj_ponudu(zahtevi[zahtev.current()]["id"], dobavljaci[dobavljac.current()][0],
                             iznos, dani, zahtevi[zahtev.current()]["verzija"], potvrda.get())
        except Exception as e:
            messagebox.showerror("Greska", f"Ponuda nije dodata: {e}", parent=prozor)
            return
        cena.delete(0, tk.END)
        rok.delete(0, tk.END)
        prikazi()
        messagebox.showinfo("Uspeh", f"Ponuda broj {p} je dodata.", parent=prozor)

    def izmeni():
        izbor=lista.curselection()
        if not izbor:
            messagebox.showerror("Greska","Izaberite ponudu u listi.",parent=prozor); return
        p=redovi_ponuda[izbor[0]]
        if not potvrda.get():
            messagebox.showerror("Greska","Potvrdite da ponuda obuhvata sve stavke.",parent=prozor); return
        try:
            iznos=round(float(cena.get().replace(",",".")),2); dani=int(rok.get())
            if not messagebox.askyesno("Izmena",f"Izmeniti ponudu {p[0]}? Prethodno odobrenje prestaje da vazi.",parent=prozor): return
            n=izmeni_ponudu(p[0],iznos,dani,potvrda.get())
            prikazi()
            messagebox.showinfo("Uspeh",f"Nova ponuda: {n}. Potrebno je novo odobrenje.",parent=prozor)
        except Exception as e: messagebox.showerror("Greska",str(e),parent=prozor)

    zahtev.bind("<<ComboboxSelected>>", promena)
    tk.Button(prozor, text="Dodaj ponudu", command=dodaj).pack(pady=5)
    tk.Button(prozor, text="Izmeni izabranu ponudu (cena/rok)", command=izmeni).pack(pady=5)
    tk.Button(prozor, text="Osvezi", command=prikazi).pack(pady=5)
    tk.Label(prozor, text="Lista ponuda (ukupne cene)").pack()
    lista.pack(fill="both", expand=True, padx=10, pady=10)
    prikazi()
