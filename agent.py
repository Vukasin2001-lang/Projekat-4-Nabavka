import tkinter as tk
from tkinter import ttk, messagebox
import threading
import queue

from dozvole import proveri_dozvolu, ima_dozvolu, aktivni_korisnik
from alati import lista_zahteva, oznaka_zahteva, POTREBNA_DOPUNA
from alati import analiza_zahteva

def otvori_agenta():
    if not proveri_dozvolu("agent"):
        return
    prozor = tk.Toplevel()
    prozor.title("AI preporuka")
    prozor.geometry("750x650")
    korisnik = aktivni_korisnik()
    aktivan = threading.Event()
    aktivan.set()
    red = queue.Queue()
    zakazano = None
    zahtevi = []

    def pristup():
        return aktivan.is_set() and ima_dozvolu("agent") and aktivni_korisnik() == korisnik

    def zatvori(event=None):
        nonlocal zakazano
        if event is not None and event.widget != prozor:
            return
        aktivan.clear()
        if zakazano is not None:
            try:
                prozor.after_cancel(zakazano)
            except tk.TclError:
                pass
            zakazano = None
        if event is None:
            prozor.destroy()

    prozor.protocol("WM_DELETE_WINDOW", zatvori)
    prozor.bind("<Destroy>", zatvori, add="+")
    tk.Label(prozor, text="Izaberite zahtev").pack(pady=10)
    zahtev = ttk.Combobox(prozor, state="readonly", width=75)
    zahtev.pack()
    status = tk.Label(prozor, text="")
    okvir = tk.Frame(prozor)
    rezultat = tk.Text(okvir, wrap="word", state="disabled")
    klizac = ttk.Scrollbar(okvir, orient="vertical", command=rezultat.yview)
    rezultat.config(yscrollcommand=klizac.set)
    klizac.pack(side="right", fill="y")
    rezultat.pack(side="left", fill="both", expand=True)

    def ispis(tekst):
        rezultat.config(state="normal")
        rezultat.delete("1.0", tk.END)
        rezultat.insert(tk.END, tekst)
        rezultat.config(state="disabled")

    def osvezi():
        if not pristup():
            return
        zahtevi[:] = [z for z in lista_zahteva() if z["status"] in ("Na cekanju", POTREBNA_DOPUNA)]
        zahtev["values"] = [oznaka_zahteva(z) for z in zahtevi]
        zahtev.set("")

    def obradi(zahtev_id):
        try:
            if not pristup(): return
            tekst = analiza_zahteva(zahtev_id)
        except Exception as e:
            tekst = f"Analiza nije zavrsena:\n{e}"
        red.put(tekst)

    def proveri_rezultat():
        nonlocal zakazano
        zakazano = None
        if not pristup():
            return
        try:
            tekst = red.get_nowait()
        except queue.Empty:
            zakazano = prozor.after(200, proveri_rezultat)
            return
        ispis(tekst)
        status.config(text="Obrada zavrsena.")
        dugme.config(state="normal")
        dugme_osvezi.config(state="normal")
        zahtev.config(state="readonly")

    def analiziraj():
        nonlocal zakazano
        if not pristup():
            return
        i = zahtev.current()
        if i < 0:
            messagebox.showerror("Greska", "Izaberite zahtev.", parent=prozor)
            return
        dugme.config(state="disabled")
        dugme_osvezi.config(state="disabled")
        zahtev.config(state="disabled")
        status.config(text="AI agent je u toku rada...")
        ispis("AI agent analizira sve stavke zahteva.\nMolimo sacekajte...")
        threading.Thread(target=obradi, args=(zahtevi[i]["id"],), daemon=True).start()
        zakazano = prozor.after(200, proveri_rezultat)

    dugme = tk.Button(prozor, text="Analiziraj ponude", width=25, command=analiziraj)
    dugme.pack(pady=10)
    dugme_osvezi = tk.Button(prozor, text="Osvezi", command=osvezi)
    dugme_osvezi.pack()
    status.pack(pady=5)
    okvir.pack(fill="both", expand=True, padx=10, pady=10)
    osvezi()
