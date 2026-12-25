"""Lokalni HTTP server. Pokretanje: python server.py"""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import sqlite3
from contextlib import closing
import poslovna_logika as p
from ai_agent import analiza_zahteva
from sesije import prijava, odjava, trenutni_token, aktivna_sesija, ima_dozvolu

PORT=8765

# Dozvoljene operacije se definisu na serveru. Klijent ne moze slati SQL
# niti izabrati proizvoljnu Python funkciju ili sam odrediti korisnicku ulogu.
RUTE={
    "lista_proizvoda":(p.lista_proizvoda,["proizvodi","zahtevi"]),
    "dodaj_proizvod":(p.dodaj_proizvod,["proizvodi"]),
    "lista_dobavljaca":(p.lista_dobavljaca,["dobavljaci","ponude"]),
    "dodaj_dobavljaca":(p.dodaj_dobavljaca,["dobavljaci"]),
    "lista_zahteva":(p.lista_zahteva,["zahtevi","agent","ponude","odobravanje","porudzbenice"]),
    "proveri_zahtev":(p.proveri_zahtev,["zahtevi","agent","ponude","odobravanje","porudzbenice"]),
    "kreiraj_zahtev":(p.kreiraj_zahtev,["zahtevi"]),
    "ucitaj_dopunu":(p.ucitaj_dopunu,["zahtevi"]),
    "dopuni_zahtev":(p.dopuni_zahtev,["zahtevi"]),
    "istorija":(p.istorija,["zahtevi","evidencija"]),
    "lista_predloga":(p.lista_predloga,["agent","odobravanje","porudzbenice","evidencija"]),
    "lista_ponuda":(p.lista_ponuda,["ponude"]),
    "dodaj_ponudu":(p.dodaj_ponudu,["ponude"]),
    "izmeni_ponudu":(p.izmeni_ponudu,["ponude"]),
    "proveri_budzet":(p.proveri_budzet,["budzet"]),
    "promeni_budzet":(p.promeni_budzet,["budzet"]),
    "snimak_zahteva":(p.snimak_zahteva,["odobravanje","porudzbenice"]),
    "pripremi_za_odobrenje":(p.pripremi_za_odobrenje,["odobravanje"]),
    "odluka":(p.odluka,["odobravanje"]),
    "lista_porudzbenica":(p.lista_porudzbenica,["porudzbenice"]),
    "kreiraj_porudzbenicu":(p.kreiraj_porudzbenicu,["porudzbenice"]),
    "analiza_zahteva":(analiza_zahteva,["agent"]),
    "lista_evidencije":(p.lista_evidencije,["evidencija"]),
    "lista_korisnika":(p.lista_korisnika,["korisnici"]),
    "kreiraj_korisnika":(p.kreiraj_korisnika,["korisnici"]),
    "promeni_korisnika":(p.promeni_korisnika,["korisnici"]),
    "lista_metrika":(p.lista_metrika,["evaluacija"])
}

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def odgovor(self,status,podaci):
        b=json.dumps(podaci,ensure_ascii=False,allow_nan=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type","application/json; charset=utf-8")
        self.send_header("Content-Length",str(len(b)))
        self.end_headers()
        try: self.wfile.write(b)
        except (BrokenPipeError,ConnectionResetError): pass
    def do_GET(self):
        if self.path=="/zdravlje": self.odgovor(200,{"ok":True,"server":"Nabavka 93"})
        else: self.odgovor(404,{"greska":"Nepoznata putanja."})
    def do_POST(self):
        oznaka=None
        try:
            if self.path!="/rpc": self.odgovor(404,{"greska":"Nepoznata putanja."}); return
            n=int(self.headers.get("Content-Length","0"))
            if not (0<n<=1_000_000): raise ValueError("Neispravna velicina zahteva.")
            data=json.loads(self.rfile.read(n))
            operacija=data["operacija"]; args=data.get("args",[]); kwargs=data.get("kwargs",{})
            if not isinstance(args,list) or not isinstance(kwargs,dict): raise ValueError("Neispravni argumenti.")
            if operacija=="prijava":
                rezultat=prijava(*args,**kwargs)
            else:
                token=self.headers.get("Authorization","").removeprefix("Bearer ")
                oznaka=trenutni_token.set(token)
                aktivna_sesija()
                if operacija=="odjava": odjava(token); rezultat=True
                else:
                    if operacija not in RUTE: raise PermissionError("Operacija nije dozvoljena.")
                    fn,dozvole=RUTE[operacija]
                    if not any(ima_dozvolu(d) for d in dozvole): raise PermissionError("Nemate dozvolu za ovu funkciju.")
                    rezultat=fn(*args,**kwargs)
            self.odgovor(200,{"rezultat":rezultat})
        except PermissionError as e: self.odgovor(403,{"greska":str(e)})
        except (ValueError,TypeError,KeyError,sqlite3.IntegrityError) as e: self.odgovor(400,{"greska":str(e)})
        except Exception as e:
            print("Greska servera:",e)
            self.odgovor(500,{"greska":"Greska u obradi na serveru."})
        finally:
            if oznaka is not None: trenutni_token.reset(oznaka)

def napravi_server(port=PORT):
    return ThreadingHTTPServer(("127.0.0.1",port),Handler)

if __name__=="__main__":
    # Migracija je zaseban eksplicitan korak.
    with closing(sqlite3.connect("nabavka.db")) as c:
        if not c.execute("SELECT 1 FROM sqlite_master WHERE name='predlozi' AND type='table'").fetchone():
            raise SystemExit("Prvo pokrenite: python baza.py")
    server=napravi_server()
    print(f"Server radi na http://127.0.0.1:{PORT}  (ostavite ovaj terminal otvoren)",flush=True)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()
