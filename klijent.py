import json, urllib.request, urllib.error

URL="http://127.0.0.1:8765/rpc"
_token=None
_korisnik=None
def poziv(operacija,*args,**kwargs):
    token=_token
    telo=json.dumps({"operacija":operacija,"args":args,"kwargs":kwargs},ensure_ascii=False,allow_nan=False).encode("utf-8")
    req=urllib.request.Request(URL,telo,headers={"Content-Type":"application/json","Authorization":"Bearer "+(token or "")})
    try:
        with urllib.request.urlopen(req,timeout=600 if operacija=="analiza_zahteva" else 30) as odgovor:
            return json.load(odgovor)["rezultat"]
    except urllib.error.HTTPError as e:
        try: tekst=json.load(e)["greska"]
        except Exception: tekst=f"Greska servera: {e.code}"
        if e.code==403: raise PermissionError(tekst)
        raise ValueError(tekst)
    except (urllib.error.URLError,TimeoutError,OSError) as e:
        raise ConnectionError("Server nije dostupan. Pokrenite python server.py u drugom terminalu.") from e

def prijavi(ime,lozinka):
    global _token,_korisnik
    r=poziv("prijava",ime,lozinka)
    _token=r["token"]; _korisnik=r
    return r
def odjavi():
    global _token,_korisnik
    if _token:
        try: poziv("odjava")
        except Exception: pass
    _token=None; _korisnik=None
def korisnik(): return _korisnik
