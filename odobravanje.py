import tkinter as tk
from tkinter import ttk, messagebox

from dozvole import proveri_dozvolu
from alati import (lista_zahteva, oznaka_zahteva, prikaz_stavki,
                   snimak_zahteva, pripremi_predlog, odluka, pripremi_za_odobrenje, nedostaci_zahteva)

def otvori_odobravanje():
    if not proveri_dozvolu("odobravanje"):
        return
    prozor = tk.Toplevel()
    prozor.title("Odobravanje zahteva")
    prozor.geometry("780x620")

    tk.Label(prozor, text="Izaberite zahtev na cekanju").pack(pady=5)
    zahtev = ttk.Combobox(prozor, state="readonly", width=85)
    zahtev.pack()
    info = tk.Text(prozor, height=7, wrap="word", state="disabled")
    info.pack(fill="x", padx=10, pady=5)
    tk.Label(prozor, text="Izaberite ponudu za sve stavke zahteva").pack()
    ponuda = ttk.Combobox(prozor, state="readonly", width=85)
    ponuda.pack()

    zahtevi = []
    ponude = []
    lista = tk.Listbox(prozor, width=100)

    def ispis(tekst):
        info.config(state="normal")
        info.delete("1.0", tk.END)
        info.insert(tk.END, tekst)
        info.config(state="disabled")

    def izaberi(event=None):
        if not proveri_dozvolu("odobravanje"):
            return
        ponude.clear()
        ponuda.set("")
        ponuda["values"] = []
        i = zahtev.current()
        if i < 0:
            ispis("")
            return
        try:
            z, budzet, p = snimak_zahteva(zahtevi[i]["id"])
            predlog = pripremi_predlog(p, budzet)
            preporuceni_id = predlog[0][3] if predlog else None
            ponude.extend(p)
            ponuda["values"] = [
                f"{p[3]} - {p[0]} | {p[1]:.2f} RSD | {p[2]} dana" +
                (" | Preporucena" if p[3] == preporuceni_id else "") +
                (" | Preko budzeta" if p[1] > budzet else "")
                for p in ponude
            ]
            s = "\n".join(f"- {s['naziv']}: {s['kolicina']}" for s in z["stavke"])
            ispis(f"Opis: {z['opis'] or 'Nije unet'}\n"
                  f"Obrazlozenje: {z['obrazlozenje'] or 'Nije uneto'}\n"
                  f"Podnosilac: {z['podnosilac'] or 'Nije evidentiran'}\n"
                  f"Budzet: {budzet:.2f} RSD\nStavke:\n{s}\n"
                  + ("" if predlog else "Nema budzetski prihvatljive ponude."))
        except Exception as e:
            ispis(str(e))

    def prikazi():
        if not proveri_dozvolu("odobravanje"):
            return
        svi = lista_zahteva()
        zahtevi[:] = [z for z in svi if z["status"] == "Na cekanju" and not nedostaci_zahteva(z)]
        zahtev["values"] = [oznaka_zahteva(z) for z in zahtevi]
        zahtev.set("")
        izaberi()
        lista.delete(0, tk.END)
        for z in svi:
            lista.insert(tk.END, f"{z['id']} | {prikaz_stavki(z)} | {z['status']} | "
                         f"Predlog: {z['odobreni_predlog_id'] or '-'} | {z['odobrio'] or '-'}")

    def promeni_status(status):
        if not proveri_dozvolu("odobravanje"):
            return
        i = zahtev.current()
        if i < 0:
            messagebox.showerror("Greska", "Izaberite zahtev.", parent=prozor)
            return
        p = ponuda.current()
        if status == "Odobren" and p < 0:
            messagebox.showerror("Greska", "Izaberite ponudu.", parent=prozor)
            return
        ponuda_id = ponude[p][3] if status == "Odobren" else None
        try:
            predlog_id=None
            if status=="Odobren":
                izabrana=ponude[p]
                pr=pripremi_za_odobrenje(zahtevi[i]["id"],ponuda_id,zahtevi[i]["verzija"],izabrana[1],izabrana[2])
                predlog_id=pr["id"]
                if not messagebox.askyesno("Odobrenje",
                    f"Predlog {predlog_id}, verzija {pr['verzija']}\n{izabrana[0]} | {izabrana[1]:.2f} RSD | {izabrana[2]} dana\nOdobriti ovaj predlog?",parent=prozor):
                    return
            odluka(zahtevi[i]["id"], status, predlog_id)
        except Exception as e:
            messagebox.showerror("Greska", str(e), parent=prozor)
            prikazi()
            return
        prikazi()
        messagebox.showinfo("Uspeh", "Status je promenjen.", parent=prozor)

    zahtev.bind("<<ComboboxSelected>>", izaberi)
    tk.Button(prozor, text="Odobri izabranu ponudu", width=25,
              command=lambda: promeni_status("Odobren")).pack(pady=10)
    tk.Button(prozor, text="Odbij zahtev", width=25,
              command=lambda: promeni_status("Odbijen")).pack(pady=5)
    tk.Button(prozor, text="Osvezi", command=prikazi).pack(pady=5)
    tk.Label(prozor, text="Lista zahteva").pack()
    lista.pack(fill="both", expand=True, padx=10, pady=10)
    prikazi()
