import tkinter as tk
from tkinter import ttk, messagebox

from dozvole import proveri_dozvolu, aktivni_korisnik, aktivna_uloga
from alati import (lista_proizvoda, istorija, lista_zahteva, prikaz_stavki, kreiraj_zahtev,
                   proveri_zahtev, nedostaci_zahteva, ucitaj_dopunu, dopuni_zahtev,
                   POTREBNA_DOPUNA)

def otvori_zahteve():
    if not proveri_dozvolu("zahtevi"):
        return

    prozor = tk.Toplevel()
    prozor.title("Zahtevi za nabavku")
    prozor.geometry("700x790")

    proizvodi = [(r[0], r[1]) for r in lista_proizvoda()]

    tk.Label(prozor, text="Izaberite proizvod").pack(pady=5)
    proizvod = ttk.Combobox(prozor, values=[f"{p[0]} - {p[1]}" for p in proizvodi],
                             state="readonly", width=48)
    proizvod.pack()
    tk.Label(prozor, text="Kolicina").pack()
    kolicina = tk.Entry(prozor)
    kolicina.pack()

    stavke = []
    zahtev_za_dopunu = None
    verzija_za_dopunu = None
    stavke_zakljucane = False
    lista_stavki = tk.Listbox(prozor, width=80, height=4)

    def prikazi_stavke():
        lista_stavki.delete(0, tk.END)
        for p, naziv, k in stavke:
            lista_stavki.insert(tk.END, f"{naziv} - {k}")

    def dodaj_stavku():
        if not proveri_dozvolu("zahtevi") or stavke_zakljucane:
            return
        try:
            indeks = proizvod.current()
            k = int(kolicina.get())
            if indeks < 0 or k <= 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Greska", "Izaberite proizvod i pozitivnu celu kolicinu.", parent=prozor)
            return
        p, naziv = proizvodi[indeks]
        for i, (postojeci, _, kolicina_stare) in enumerate(stavke):
            if p == postojeci:
                stavke[i] = (p, naziv, kolicina_stare + k)
                break
        else:
            stavke.append((p, naziv, k))
        kolicina.delete(0, tk.END)
        prikazi_stavke()

    def ukloni_stavku():
        if not proveri_dozvolu("zahtevi") or stavke_zakljucane:
            return
        izabrano = lista_stavki.curselection()
        if izabrano:
            del stavke[izabrano[0]]
            prikazi_stavke()

    dugmad = tk.Frame(prozor)
    dugmad.pack(pady=5)
    dugme_dodaj = tk.Button(dugmad, text="Dodaj stavku", command=dodaj_stavku)
    dugme_dodaj.pack(side="left", padx=5)
    dugme_ukloni = tk.Button(dugmad, text="Ukloni stavku", command=ukloni_stavku)
    dugme_ukloni.pack(side="left", padx=5)
    tk.Label(prozor, text="Stavke zahteva").pack()
    lista_stavki.pack(padx=10, fill="x")

    tk.Label(prozor, text="Opis zahteva").pack(pady=(6, 0))
    opis = tk.Text(prozor, height=3, width=80, wrap="word")
    opis.pack(padx=10, fill="x")
    tk.Label(prozor, text="Obrazlozenje nabavke").pack(pady=(6, 0))
    obrazlozenje = tk.Text(prozor, height=3, width=80, wrap="word")
    obrazlozenje.pack(padx=10, fill="x")
    rezim = tk.Label(prozor, text="Novi zahtev", wraplength=650)
    rezim.pack(pady=5)

    podaci = []
    lista = tk.Listbox(prozor, width=80, height=6)
    detalji = tk.Text(prozor, height=6, width=80, wrap="word", state="disabled")

    def prikazi_detalje_tekst(tekst):
        detalji.config(state="normal")
        detalji.delete("1.0", tk.END)
        detalji.insert(tk.END, tekst)
        detalji.config(state="disabled")

    def prikazi():
        if not proveri_dozvolu("zahtevi"):
            return
        podnosilac = aktivni_korisnik() if aktivna_uloga() == "Podnosilac" else None
        podaci[:] = lista_zahteva(podnosilac=podnosilac)
        lista.delete(0, tk.END)
        for z in podaci:
            lista.insert(tk.END, f"{z['id']} | v{z['verzija']} | {prikaz_stavki(z)} | {z['status']}")
        prikazi_detalje_tekst("")

    def prikazi_detalje(event=None):
        if not proveri_dozvolu("zahtevi"):
            return
        izbor = lista.curselection()
        if not izbor:
            return
        z = podaci[izbor[0]]
        s = "\n".join(f"- {s['naziv']}: {s['kolicina']}" for s in z["stavke"])
        tekst = (f"Zahtev {z['id']} | Verzija {z['verzija']} | {z['status']}\n"
                 f"Podnosilac: {z['podnosilac'] or 'Nije evidentiran'}\n"
                 f"Datum: {z['datum_kreiranja'] or 'Nije evidentiran'}\n"
                 f"Opis: {z['opis'] or 'Nije unet'}\n"
                 f"Obrazlozenje: {z['obrazlozenje'] or 'Nije uneto'}\n{s}")
        if z["status"] == POTREBNA_DOPUNA:
            tekst += "\nNedostaju podaci:\n" + "\n".join("- " + n for n in nedostaci_zahteva(z))
        prikazi_detalje_tekst(tekst)

    def zakljucaj_stavke(zakljucaj):
        nonlocal stavke_zakljucane
        stavke_zakljucane = zakljucaj
        stanje = "disabled" if zakljucaj else "normal"
        proizvod.config(state="disabled" if zakljucaj else "readonly")
        kolicina.config(state=stanje)
        dugme_dodaj.config(state=stanje)
        dugme_ukloni.config(state=stanje)

    def novi_zahtev():
        nonlocal zahtev_za_dopunu, verzija_za_dopunu
        zahtev_za_dopunu = None
        verzija_za_dopunu = None
        zakljucaj_stavke(False)
        stavke.clear()
        prikazi_stavke()
        proizvod.set("")
        kolicina.delete(0, tk.END)
        opis.delete("1.0", tk.END)
        obrazlozenje.delete("1.0", tk.END)
        rezim.config(text="Novi zahtev")
        sacuvaj_dugme.config(text="Sacuvaj zahtev")

    def ucitaj():
        nonlocal zahtev_za_dopunu, verzija_za_dopunu
        if not proveri_dozvolu("zahtevi"):
            return
        izbor = lista.curselection()
        if not izbor:
            messagebox.showerror("Greska", "Izaberite zahtev iz donje liste.", parent=prozor)
            return
        try:
            z, ima_ponude = ucitaj_dopunu(podaci[izbor[0]]["id"])
        except Exception as e:
            messagebox.showerror("Greska", str(e), parent=prozor)
            return
        if (stavke or opis.get("1.0", "end-1c").strip() or obrazlozenje.get("1.0", "end-1c").strip()):
            if not messagebox.askyesno("Dopuna", "Ucitaj izabrani zahtev umesto trenutnog unosa?", parent=prozor):
                return
        novi_zahtev()
        zahtev_za_dopunu = z["id"]
        verzija_za_dopunu = z["verzija"]
        stavke[:] = [(s["proizvod_id"], s["naziv"], s["kolicina"]) for s in z["stavke"]]
        prikazi_stavke()
        opis.insert("1.0", z["opis"])
        obrazlozenje.insert("1.0", z["obrazlozenje"])
        zakljucaj_stavke(ima_ponude)
        rezim.config(text=f"Izmena zahteva {zahtev_za_dopunu} | verzija {verzija_za_dopunu}")
        sacuvaj_dugme.config(text="Sacuvaj dopunu/izmenu")

    def sacuvaj():
        if not proveri_dozvolu("zahtevi"):
            return
        tekst_opisa = opis.get("1.0", "end-1c").strip()
        tekst_obrazlozenja = obrazlozenje.get("1.0", "end-1c").strip()
        nedostaci = nedostaci_zahteva({"opis": tekst_opisa, "obrazlozenje": tekst_obrazlozenja,
                                     "stavke": [{"kolicina": k} for _, _, k in stavke]})
        if nedostaci:
            poruka = "Nedostaju:\n" + "\n".join(nedostaci) + "\n\nSacuvati zahtev za dopunu?"
            if not messagebox.askyesno("Nepotpun zahtev", poruka, parent=prozor):
                return
        try:
            unos = [(p, k) for p, _, k in stavke]
            if zahtev_za_dopunu is None:
                zahtev_id = kreiraj_zahtev(unos, tekst_opisa, tekst_obrazlozenja)
                status = proveri_zahtev(zahtev_id)["status"]
            else:
                zahtev_id = zahtev_za_dopunu
                if not messagebox.askyesno("Izmena", "Ako izmenite zahtev, prethodne ponude i odobrenje nece vaziti. Nastaviti?", parent=prozor):
                    return
                status = dopuni_zahtev(zahtev_id, unos, tekst_opisa, tekst_obrazlozenja, verzija_za_dopunu)
        except Exception as e:
            messagebox.showerror("Greska", f"Zahtev nije sacuvan: {e}", parent=prozor)
            return
        novi_zahtev()
        prikazi()
        messagebox.showinfo("Uspeh", f"Zahtev broj {zahtev_id} je sacuvan.\nStatus: {status}", parent=prozor)

    def prikazi_istoriju():
        izbor=lista.curselection()
        if not izbor:
            messagebox.showerror("Greska","Izaberite zahtev iz liste.",parent=prozor); return
        try: podaci_istorije=istorija(podaci[izbor[0]]["id"])
        except Exception as e:
            messagebox.showerror("Greska",str(e),parent=prozor); return
        import json
        tekst=""
        for v,razlog,korisnik,datum,snimak in podaci_istorije:
            j=json.loads(snimak)
            tekst+=f"Verzija {v} | {razlog} | {datum} | {korisnik or '-'}\n"
            tekst+=f"Opis: {j['opis']}\nObrazlozenje: {j['obrazlozenje']}\n{prikaz_stavki(j)}\n\n"
        prikazi_detalje_tekst(tekst)

    akcije = tk.Frame(prozor)
    akcije.pack(pady=5)
    sacuvaj_dugme = tk.Button(akcije, text="Sacuvaj zahtev", command=sacuvaj, width=25)
    sacuvaj_dugme.pack(side="left", padx=5)
    tk.Button(akcije, text="Novi zahtev / otkazi unos", command=novi_zahtev).pack(side="left", padx=5)
    tk.Label(prozor, text="Lista zahteva").pack()
    lista.pack(fill="x", padx=10, pady=5)
    lista.bind("<<ListboxSelect>>", prikazi_detalje)
    donja=tk.Frame(prozor); donja.pack(pady=5)
    tk.Button(donja, text="Ucitaj zahtev za dopunu/izmenu", command=ucitaj).pack(side="left",padx=5)
    tk.Button(donja, text="Istorija verzija", command=prikazi_istoriju).pack(side="left",padx=5)
    detalji.pack(fill="both", expand=True, padx=10, pady=5)
    prikazi()
