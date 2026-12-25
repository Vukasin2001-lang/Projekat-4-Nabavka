import tkinter as tk
from tkinter import messagebox
from klijent import prijavi

def prijava():
    prozor=tk.Tk()
    prozor.title("Prijava korisnika")
    prozor.geometry("350x260")
    rezultat=None
    tk.Label(prozor,text="PRIJAVA KORISNIKA",font=("Arial",14,"bold")).pack(pady=15)
    tk.Label(prozor,text="Korisnicko ime").pack()
    ime=tk.Entry(prozor); ime.pack()
    tk.Label(prozor,text="Lozinka").pack()
    lozinka=tk.Entry(prozor,show="*"); lozinka.pack()
    def proveri(event=None):
        nonlocal rezultat
        try: r=prijavi(ime.get().strip(),lozinka.get())
        except Exception as e:
            messagebox.showerror("Prijava",str(e),parent=prozor)
            return
        rezultat=(r["ime"],r["uloga"])
        prozor.destroy()
    tk.Button(prozor,text="Prijavi se",width=20,command=proveri).pack(pady=15)
    prozor.bind("<Return>",proveri)
    prozor.mainloop()
    return rezultat
