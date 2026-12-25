import sqlite3, hashlib, hmac, secrets, threading, time
from contextvars import ContextVar
from contextlib import closing
from pravila import DOZVOLE

trenutni_token = ContextVar("trenutni_token", default=None)
_sesije = {}
_brava = threading.Lock()
TRAJANJE = 8 * 3600

def prijava(ime, lozinka):
    if not isinstance(ime, str) or not isinstance(lozinka, str) or len(lozinka) > 500:
        raise PermissionError("Pogresni podaci za prijavu.")
    with closing(sqlite3.connect("nabavka.db")) as c:
        red = c.execute("SELECT korisnicko_ime, lozinka, uloga, aktivan FROM korisnici WHERE korisnicko_ime = ?",
                        (ime.strip(),)).fetchone()
    if not red or not red[3] or red[2] not in DOZVOLE:
        raise PermissionError("Pogresni podaci za prijavu ili neaktivan nalog.")
    try:
        salt, h = red[1].split(":")
        provera = hashlib.pbkdf2_hmac("sha256", lozinka.encode(), bytes.fromhex(salt), 600000).hex()
    except (ValueError, TypeError):
        raise PermissionError("Pogresni podaci za prijavu.")
    if not hmac.compare_digest(provera, h):
        raise PermissionError("Pogresni podaci za prijavu.")
    token = secrets.token_urlsafe(32)
    with _brava:
        _sesije[token] = (red[0], time.monotonic() + TRAJANJE)
    return {"token": token, "ime": red[0], "uloga": red[2], "dozvole": DOZVOLE[red[2]]}

def odjava(token):
    with _brava:
        _sesije.pop(token, None)

def ponisti_korisnika(ime):
    with _brava:
        for t, (i, _) in list(_sesije.items()):
            if i == ime: del _sesije[t]

def aktivna_sesija():
    token = trenutni_token.get()
    with _brava:
        podatak = _sesije.get(token)
    if not podatak or podatak[1] <= time.monotonic():
        raise PermissionError("Sesija nije aktivna. Prijavite se ponovo.")
    with closing(sqlite3.connect("nabavka.db")) as c:
        r = c.execute("SELECT uloga, aktivan FROM korisnici WHERE korisnicko_ime = ?", (podatak[0],)).fetchone()
    if not r or not r[1] or r[0] not in DOZVOLE:
        raise PermissionError("Nalog nije aktivan.")
    return podatak[0], r[0]

def aktivni_korisnik(): return aktivna_sesija()[0]
def aktivna_uloga(): return aktivna_sesija()[1]
def ima_dozvolu(funkcija):
    try: return funkcija in DOZVOLE[aktivna_uloga()]
    except PermissionError: return False
def zahtevaj(funkcija):
    ime, uloga = aktivna_sesija()
    if funkcija not in DOZVOLE[uloga]: raise PermissionError("Nemate dozvolu za ovu funkciju.")
    return ime
