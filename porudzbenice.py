import tkinter as tk
from tkinter import ttk, messagebox

from dozvole import proveri_dozvolu
from alati import (lista_porudzbenica, lista_zahteva, oznaka_zahteva, prikaz_stavki,
                   snimak_zahteva, kreiraj_porudzbenicu, nedostaci_zahteva)

def otvori_porudzbenice():
    if not proveri_dozvolu("porudzbenice"):
        return
    prozor = tk.Toplevel()
    prozor.title("Porudzbenice")
    prozor.geometry("850x600")
    tk.Label(prozor, text="Izaberite odobreni zahtev").pack(pady=5)
    zahtev = ttk.Combobox(prozor, state="readonly", width=90)
    zahtev.pack()
    info = tk.Text(prozor, height=9, wrap="word", state="disabled")
    info.pack(fill="x", padx=10, pady=5)

    zahtevi = []
    lista = tk.Listbox(prozor, width=110)

    def ispis(tekst):
        info.config(state="normal")
        info.delete("1.0", tk.END)
        info.insert(tk.END, tekst)
        info.config(state="disabled")

    def izaberi(event=None):
        if not proveri_dozvolu("porudzbenice"):
            return
        i = zahtev.current()
        if i < 0:
            ispis("")
            return
        try:
            z, budzet, ponude = snimak_zahteva(zahtevi[i]["id"])
            p = next((p for p in ponude if p[3] == z["odobrena_ponuda_id"]), None)
            stavke = "\n".join(f"- {s['naziv']}: {s['kolicina']}" for s in z["stavke"])
            tekst = f"Zahtev {z['id']} | {z['status']}\nStavke:\n{stavke}\n"
            if p:
                tekst += (f"Odobreni predlog: {z['odobreni_predlog_id']} | Ponuda: {p[3]} | {p[0]}\n"
                          f"Ukupna cena: {p[1]:.2f} RSD | Rok: {p[2]} dana\n"
                          f"Odobrio: {z['odobrio'] or 'Nije evidentiran'}\n"
                          f"Budzet: {budzet:.2f} RSD")
            else:
                tekst += "Nema evidentirane odobrene ponude."
            ispis(tekst)
        except Exception as e:
            ispis(str(e))

    def prikazi():
        if not proveri_dozvolu("porudzbenice"):
            return
        svi = lista_zahteva()
        zahtevi[:] = [z for z in svi if z["status"] == "Odobren" and not nedostaci_zahteva(z)]
        zahtev["values"] = [oznaka_zahteva(z) for z in zahtevi]
        zahtev.set("")
        ispis("")
        mapa = {z["id"]: prikaz_stavki(z) for z in svi}
        podaci = lista_porudzbenica()
        lista.delete(0, tk.END)
        for n in podaci:
            lista.insert(tk.END, f"{n[0]} | Zahtev {n[1]} | {mapa.get(n[1], '-')} | "
                         f"{n[2]} | {n[3]:.2f} RSD | {n[4]} | Predlog {n[5] or 'stari zapis'}")

    def kreiraj():
        if not proveri_dozvolu("porudzbenice"):
            return
        i = zahtev.current()
        if i < 0:
            messagebox.showerror("Greska", "Izaberite zahtev.", parent=prozor)
            return
        try:
            n = kreiraj_porudzbenicu(zahtevi[i]["id"],zahtevi[i]["odobreni_predlog_id"])
        except Exception as e:
            messagebox.showerror("Greska", str(e), parent=prozor)
            prikazi()
            return
        prikazi()
        messagebox.showinfo("Uspeh", f"Porudzbenica broj {n} je kreirana.", parent=prozor)

    zahtev.bind("<<ComboboxSelected>>", izaberi)
    tk.Button(prozor, text="Kreiraj porudzbenicu", command=kreiraj).pack(pady=10)
    tk.Button(prozor, text="Osvezi", command=prikazi).pack(pady=5)
    tk.Label(prozor, text="Lista porudzbenica").pack()
    lista.pack(fill="both", expand=True, padx=10, pady=10)
    prikazi()
