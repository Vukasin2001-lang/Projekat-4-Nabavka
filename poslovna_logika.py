import sqlite3
import math, json, hashlib, os
from pravila import POTREBNA_DOPUNA, nedostaci_zahteva, prikaz_stavki, oznaka_zahteva, pripremi_predlog, oceni_ponudu, DOZVOLE
from sesije import zahtevaj as _dozvola, aktivna_uloga, aktivni_korisnik, ponisti_korisnika
from contextlib import contextmanager
from datetime import datetime

@contextmanager
def baza(upis=False):
    konekcija = sqlite3.connect("nabavka.db")
    konekcija.execute("PRAGMA foreign_keys = ON")
    try:
        if upis:
            konekcija.execute("BEGIN IMMEDIATE")
        yield konekcija
        konekcija.commit()
    except Exception:
        konekcija.rollback()
        raise
    finally:
        konekcija.close()

def _zahtev(c, zahtev_id):
    red = c.execute("""SELECT id, status, opis, obrazlozenje, podnosilac,
                      datum_kreiranja, odobrena_ponuda_id, odobrio, datum_odobrenja, verzija, odobreni_predlog_id
                      FROM zahtevi WHERE id = ?""", (zahtev_id,)).fetchone()
    if red is None:
        return None
    stavke = c.execute("""SELECT p.id, p.naziv, s.kolicina
                          FROM stavke_zahteva s JOIN proizvodi p ON p.id = s.proizvod_id
                          WHERE s.zahtev_id = ? ORDER BY s.id""", (zahtev_id,)).fetchall()
    return {
        "id": red[0], "status": red[1], "opis": red[2] or "",
        "obrazlozenje": red[3] or "", "podnosilac": red[4],
        "datum_kreiranja": red[5], "odobrena_ponuda_id": red[6],
        "odobrio": red[7], "datum_odobrenja": red[8], "verzija": red[9], "odobreni_predlog_id": red[10],
        "stavke": [{"proizvod_id": s[0], "naziv": s[1], "kolicina": s[2]} for s in stavke]
    }

def proveri_zahtev(zahtev_id):
    with baza() as c:
        z = _zahtev(c, zahtev_id)
        if z and aktivna_uloga()=="Podnosilac" and z["podnosilac"]!=aktivni_korisnik():
            raise PermissionError("Nemate pristup tudjem zahtevu.")
        return z

def lista_zahteva(status=None, podnosilac=None):
    with baza() as c:
        sql = "SELECT id FROM zahtevi WHERE 1=1"
        param = []
        if status is not None:
            sql += " AND status = ?"
            param.append(status)
        if aktivna_uloga() == "Podnosilac":
            podnosilac = aktivni_korisnik()
        if podnosilac is not None:
            sql += " AND podnosilac = ?"
            param.append(podnosilac)
        return [_zahtev(c, r[0]) for r in c.execute(sql + " ORDER BY id", param).fetchall()]

def _budzet(c):
    red = c.execute("SELECT iznos FROM budzet WHERE id = 1").fetchone()
    if not red:
        raise ValueError("Budzet nije pronadjen.")
    return red[0]

def proveri_budzet():
    with baza() as c:
        return _budzet(c)

def _ponude(c, zahtev_id):
    return c.execute("""SELECT d.naziv, p.cena, p.rok, p.id
                        FROM ponude p JOIN dobavljaci d ON d.id = p.dobavljac_id
                        JOIN zahtevi z ON z.id=p.zahtev_id
                        WHERE p.zahtev_id = ? AND p.verzija_zahteva=z.verzija AND p.aktivna=1 ORDER BY p.id""", (zahtev_id,)).fetchall()

def pronadji_dobavljace(zahtev_id):
    with baza() as c:
        return _ponude(c, zahtev_id)

def proveri_ponudu(zahtev_id, ponuda_id):
    return next((p for p in pronadji_dobavljace(zahtev_id) if p[3] == ponuda_id), None)

def snimak_zahteva(zahtev_id, samo_potpuni=False):
    # Jedno citanje baze: svi alati koriste isti skup podataka.
    with baza() as c:
        c.execute("BEGIN")
        zahtev = _zahtev(c, zahtev_id)
        if zahtev is None:
            raise ValueError("Zahtev nije pronadjen.")
        if samo_potpuni and (nedostaci_zahteva(zahtev) or zahtev["status"] == POTREBNA_DOPUNA):
            return zahtev, None, []
        return zahtev, _budzet(c), _ponude(c, zahtev_id)

def _evidentiraj(c, zahtev_id, aktivnost, rezultat):
    c.execute("""INSERT INTO evidencija_agenta (zahtev_id, aktivnost, rezultat)
                 VALUES (?, ?, ?)""", (zahtev_id, aktivnost, str(rezultat)))

def evidentiraj(zahtev_id, aktivnost, rezultat):
    with baza(upis=True) as c:
        _evidentiraj(c, zahtev_id, aktivnost, rezultat)

def _validiraj_stavke(stavke):
    if any(type(p) is not int or p <= 0 or type(k) is not int or k <= 0 for p, k in stavke):
        raise ValueError("Stavka mora imati proizvod i pozitivnu celu kolicinu.")
    if len({p for p, _ in stavke}) != len(stavke):
        raise ValueError("Isti proizvod ne moze biti unet vise puta.")

def _nedostaci_unosa(stavke, opis, obrazlozenje):
    return nedostaci_zahteva({"opis": opis, "obrazlozenje": obrazlozenje,
                            "stavke": [{"kolicina": k} for _, k in stavke]})

def _status_zahteva(nedostaci):
    return POTREBNA_DOPUNA if nedostaci else "Na cekanju"

def _upisi_stavke(c, zahtev_id, stavke):
    c.executemany("""INSERT INTO stavke_zahteva (zahtev_id, proizvod_id, kolicina)
                     VALUES (?, ?, ?)""", [(zahtev_id, p, k) for p, k in stavke])

def kreiraj_zahtev(stavke, opis, obrazlozenje):
    korisnik = _dozvola("zahtevi")
    _validiraj_stavke(stavke)
    opis, obrazlozenje = opis.strip(), obrazlozenje.strip()
    nedostaci = _nedostaci_unosa(stavke, opis, obrazlozenje)
    status = _status_zahteva(nedostaci)
    prvi, kolicina = stavke[0] if stavke else (None, None)
    with baza(upis=True) as c:
        z = c.execute("""INSERT INTO zahtevi
            (proizvod_id, kolicina, opis, obrazlozenje, podnosilac, datum_kreiranja, status)
            VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (prvi, kolicina, opis, obrazlozenje, korisnik,
             datetime.now().isoformat(sep=" ", timespec="seconds"), status))
        zahtev_id = z.lastrowid
        _upisi_stavke(c, zahtev_id, stavke)
        _istorija(c, zahtev_id, korisnik, "Kreiranje zahteva")
        _evidentiraj(c, zahtev_id, "Kreiranje zahteva",
                     f"Podnosilac: {korisnik}; stavki: {len(stavke)}; status: {status}")
        if nedostaci:
            _evidentiraj(c, zahtev_id, "Potrebna dopuna", "; ".join(nedostaci))
        return zahtev_id

def _sadrzaj(z):
    return {"opis":z["opis"],"obrazlozenje":z["obrazlozenje"],"stavke":z["stavke"]}

def _json(p): return json.dumps(p,ensure_ascii=False,sort_keys=True)

def _istorija(c, zahtev_id, korisnik, razlog):
    z=_zahtev(c,zahtev_id)
    c.execute("INSERT INTO istorija_zahteva(zahtev_id,verzija,snimak,korisnik,razlog) VALUES (?,?,?,?,?)",
              (zahtev_id,z["verzija"],_json(_sadrzaj(z)),korisnik,razlog))

def _provera_izmene(c,zahtev_id,korisnik):
    z=_zahtev(c,zahtev_id)
    if not z: raise ValueError("Zahtev nije pronadjen.")
    if aktivna_uloga()!="Administrator" and z["podnosilac"]!=korisnik:
        raise PermissionError("Mozete izmeniti samo svoj zahtev.")
    if z["status"] not in (POTREBNA_DOPUNA,"Na cekanju","Odobren"):
        raise ValueError("Zavrsen ili odbijen zahtev se ne menja.")
    return z

def ucitaj_dopunu(zahtev_id):
    korisnik=_dozvola("zahtevi")
    with baza() as c:
        return _provera_izmene(c,zahtev_id,korisnik), False

def _ponisti_odobrenje(c,z,korisnik,razlog):
    if z["odobreni_predlog_id"]:
        c.execute("INSERT INTO odobrenja(zahtev_id,predlog_id,odluka,korisnik) VALUES (?,?,?,?)",
                  (z["id"],z["odobreni_predlog_id"],"Ponisteno",korisnik))
        _evidentiraj(c,z["id"],"Ponisteno odobrenje",razlog)
    c.execute("""UPDATE zahtevi SET odobreni_predlog_id=NULL,odobrena_ponuda_id=NULL,
            odobrio=NULL,datum_odobrenja=NULL,status='Na cekanju' WHERE id=?""",(z["id"],))

def dopuni_zahtev(zahtev_id, stavke, opis, obrazlozenje, ocekivana_verzija):
    korisnik=_dozvola("zahtevi")
    _validiraj_stavke(stavke); stavke=[tuple(s) for s in stavke]
    opis,obrazlozenje=opis.strip(),obrazlozenje.strip()
    nedostaci=_nedostaci_unosa(stavke,opis,obrazlozenje)
    status=_status_zahteva(nedostaci)
    prvi,kolicina=stavke[0] if stavke else (None,None)
    with baza(upis=True) as c:
        z=_provera_izmene(c,zahtev_id,korisnik)
        if z["verzija"]!=ocekivana_verzija: raise ValueError("Zahtev je promenjen. Ucitajte ponovo.")
        stare=[(s["proizvod_id"],s["kolicina"]) for s in z["stavke"]]
        if sorted(stare)==sorted(stavke) and z["opis"]==opis and z["obrazlozenje"]==obrazlozenje:
            return z["status"]
        _ponisti_odobrenje(c,z,korisnik,"Izmena zahteva")
        c.execute("DELETE FROM stavke_zahteva WHERE zahtev_id=?",(zahtev_id,))
        _upisi_stavke(c,zahtev_id,stavke)
        c.execute("""UPDATE zahtevi SET proizvod_id=?,kolicina=?,opis=?,obrazlozenje=?,
                     status=?,verzija=verzija+1 WHERE id=?""",
                  (prvi,kolicina,opis,obrazlozenje,status,zahtev_id))
        _istorija(c,zahtev_id,korisnik,"Dopuna/izmena zahteva")
        _evidentiraj(c,zahtev_id,"Nova verzija zahteva",
                     f"v{z['verzija']+1}; {status}; prethodne ponude ostaju u istoriji.")
        return status

def istorija(zahtev_id):
    with baza() as c:
        z=_zahtev(c,zahtev_id)
        if not z: raise ValueError("Zahtev nije pronadjen.")
        if aktivna_uloga()=="Podnosilac" and z["podnosilac"]!=aktivni_korisnik():
            raise PermissionError("Nemate pristup tudjem zahtevu.")
        return c.execute("""SELECT verzija,razlog,korisnik,datum,snimak FROM istorija_zahteva
                          WHERE zahtev_id=? ORDER BY verzija""",(zahtev_id,)).fetchall()

def evidentiraj_proveru_dopune(zahtev_id, ocekivani_zahtev, rezim):
    _dozvola("agent")
    with baza(upis=True) as c:
        z = _zahtev(c, zahtev_id)
        if z != ocekivani_zahtev:
            raise ValueError("Zahtev je promenjen tokom analize. Osvezite zahtev.")
        nedostaci = nedostaci_zahteva(z)
        if not nedostaci:
            raise ValueError("Nema podataka za dopunu.")
        if z["status"] not in ("Na cekanju", POTREBNA_DOPUNA):
            raise ValueError("Zahtev nije u obradi.")
        c.execute("UPDATE zahtevi SET status = ? WHERE id = ?", (POTREBNA_DOPUNA, zahtev_id))
        _evidentiraj(c, zahtev_id, "Zatrazena dopuna", f"{rezim}; " + "; ".join(nedostaci))
        return nedostaci

def _cena_rok(cena,rok):
    if type(cena) not in (int,float) or not math.isfinite(cena) or cena<=0 or type(rok) is not int or rok<=0:
        raise ValueError("Cena i rok moraju biti veci od nule.")
    cena=round(cena,2)
    if cena<=0: raise ValueError("Cena je premala.")
    return cena

def dodaj_ponudu(zahtev_id,dobavljac_id,cena,rok,ocekivana_verzija,potvrda):
    _dozvola("ponude")
    cena=_cena_rok(cena,rok)
    if potvrda is not True: raise ValueError("Potvrdite da ponuda obuhvata sve stavke.")
    with baza(upis=True) as c:
        z=_zahtev(c,zahtev_id)
        if not z or z["status"]!="Na cekanju" or nedostaci_zahteva(z) or z["verzija"]!=ocekivana_verzija:
            raise ValueError("Unesite ponudu za aktuelnu verziju potpunog zahteva na cekanju.")
        r=c.execute("INSERT INTO ponude(zahtev_id,dobavljac_id,cena,rok,verzija_zahteva) VALUES (?,?,?,?,?)",
                    (zahtev_id,dobavljac_id,cena,rok,z["verzija"]))
        _evidentiraj(c,zahtev_id,"Dodavanje ponude",f"ID {r.lastrowid}; v{z['verzija']}; {cena:.2f} RSD")
        return r.lastrowid

def izmeni_ponudu(ponuda_id,cena,rok,potvrda):
    korisnik=_dozvola("ponude"); cena=_cena_rok(cena,rok)
    if potvrda is not True: raise ValueError("Potvrdite sve stavke.")
    with baza(upis=True) as c:
        p=c.execute("SELECT zahtev_id,dobavljac_id,cena,rok,verzija_zahteva,aktivna FROM ponude WHERE id=?",(ponuda_id,)).fetchone()
        if not p: raise ValueError("Ponuda ne postoji.")
        z=_zahtev(c,p[0])
        if z["status"] not in ("Na cekanju","Odobren") or p[4]!=z["verzija"] or not p[5]:
            raise ValueError("Ponuda vise nije aktuelna.")
        if p[2]==cena and p[3]==rok: raise ValueError("Unesite novu cenu ili rok.")
        _ponisti_odobrenje(c,z,korisnik,"Promena cene/roka ponude")
        c.execute("UPDATE ponude SET aktivna=0 WHERE id=?",(ponuda_id,))
        r=c.execute("INSERT INTO ponude(zahtev_id,dobavljac_id,cena,rok,verzija_zahteva) VALUES (?,?,?,?,?)",
                    (p[0],p[1],cena,rok,p[4]))
        _evidentiraj(c,p[0],"Izmena ponude",f"Stara {ponuda_id}; nova {r.lastrowid}; potrebno novo odobrenje.")
        return r.lastrowid

def _verzija_predloga(c,z,p,izvor):
    ponude=_ponude(c,z["id"])
    # Snimak sadrzi kompletne uslove, ID dobavljaca i celu tabelu aktuelnih ponuda.
    dobavljac_id=c.execute("SELECT dobavljac_id FROM ponude WHERE id=?",(p[3],)).fetchone()[0]
    snimak=_json({"zahtev":_sadrzaj(z),"verzija":z["verzija"],"ponuda":p,
                  "dobavljac_id":dobavljac_id,"ponude":ponude})
    postojeci=c.execute("""SELECT id,verzija FROM predlozi WHERE zahtev_id=? AND verzija_zahteva=?
        AND snimak=? ORDER BY verzija DESC LIMIT 1""",(z["id"],z["verzija"],snimak)).fetchone()
    if postojeci: return {"id":postojeci[0],"verzija":postojeci[1]}
    v=c.execute("SELECT coalesce(max(verzija),0)+1 FROM predlozi WHERE zahtev_id=?",(z["id"],)).fetchone()[0]
    r=c.execute("""INSERT INTO predlozi(zahtev_id,verzija,verzija_zahteva,ponuda_id,cena,rok,ocena,snimak,izvor)
                 VALUES (?,?,?,?,?,?,?,?,?)""",
                (z["id"],v,z["verzija"],p[3],p[1],p[2],oceni_ponudu(p,ponude),snimak,izvor))
    _evidentiraj(c,z["id"],"Kreiran predlog",f"ID {r.lastrowid}; predlog v{v}; zahtev v{z['verzija']}; {izvor}")
    return {"id":r.lastrowid,"verzija":v}

def sacuvaj_ai_predlog(zahtev_id,snimak,izvor):
    _dozvola("agent")
    with baza(upis=True) as c:
        z=_zahtev(c,zahtev_id)
        if (z,_budzet(c),_ponude(c,zahtev_id))!=snimak: raise ValueError("Podaci su promenjeni tokom analize.")
        predlog=pripremi_predlog(snimak[2],snimak[1])
        if not predlog: return None
        return _verzija_predloga(c,z,predlog[0],izvor)

def pripremi_za_odobrenje(zahtev_id,ponuda_id,verzija,cena,rok):
    _dozvola("odobravanje")
    with baza(upis=True) as c:
        z=_zahtev(c,zahtev_id)
        if not z or z["status"]!="Na cekanju" or nedostaci_zahteva(z) or z["verzija"]!=verzija:
            raise ValueError("Zahtev nije spreman ili je promenjen.")
        p=next((p for p in _ponude(c,zahtev_id) if p[3]==ponuda_id),None)
        if not p or p[1]!=cena or p[2]!=rok: raise ValueError("Ponuda je promenjena. Osvezite prikaz.")
        if p[1]>_budzet(c): raise ValueError("Nedovoljan budzet.")
        return _verzija_predloga(c,z,p,"Rucni izbor")

def _validan_predlog(c,z,predlog_id):
    pr=c.execute("SELECT verzija_zahteva,ponuda_id,cena,rok,snimak FROM predlozi WHERE id=? AND zahtev_id=?",
                 (predlog_id,z["id"])).fetchone()
    if not pr or pr[0]!=z["verzija"]: raise ValueError("Predlog je zastareo.")
    p=next((p for p in _ponude(c,z["id"]) if p[3]==pr[1]),None)
    if not p or p[1]!=pr[2] or p[2]!=pr[3]: raise ValueError("Ponuda predloga vise nije vazeca.")
    dobavljac_id=c.execute("SELECT dobavljac_id FROM ponude WHERE id=?",(p[3],)).fetchone()[0]
    aktuelno=_json({"zahtev":_sadrzaj(z),"verzija":z["verzija"],"ponuda":p,
                    "dobavljac_id":dobavljac_id,"ponude":_ponude(c,z["id"])})
    if aktuelno!=pr[4]: raise ValueError("Podaci predloga su promenjeni. Potrebno novo odobrenje.")
    return p

def odluka(zahtev_id,status,predlog_id=None):
    korisnik=_dozvola("odobravanje")
    if status not in ("Odobren","Odbijen"): raise ValueError("Nepoznata odluka.")
    with baza(upis=True) as c:
        z=_zahtev(c,zahtev_id)
        if not z or z["status"]!="Na cekanju" or nedostaci_zahteva(z):
            raise ValueError("Zahtev nije potpun ili vise nije na cekanju.")
        ponuda_id=None
        if status=="Odobren":
            p=_validan_predlog(c,z,predlog_id)
            if p[1]>_budzet(c): raise ValueError("Nedovoljan budzet.")
            ponuda_id=p[3]
        else: predlog_id=None
        c.execute("""UPDATE zahtevi SET status=?,odobrena_ponuda_id=?,odobreni_predlog_id=?,
            odobrio=?,datum_odobrenja=CURRENT_TIMESTAMP WHERE id=?""",
                  (status,ponuda_id,predlog_id,korisnik,zahtev_id))
        c.execute("INSERT INTO odobrenja(zahtev_id,predlog_id,odluka,korisnik) VALUES (?,?,?,?)",
                  (zahtev_id,predlog_id,status,korisnik))
        _evidentiraj(c,zahtev_id,status,f"Korisnik: {korisnik}; predlog: {predlog_id}")

def kreiraj_porudzbenicu(zahtev_id,predlog_id):
    korisnik=_dozvola("porudzbenice")
    with baza(upis=True) as c:
        z=_zahtev(c,zahtev_id)
        if not z or z["status"]!="Odobren" or not z["odobreni_predlog_id"] or predlog_id!=z["odobreni_predlog_id"] or nedostaci_zahteva(z):
            raise ValueError("Nema vazeceg odobrenog predloga. Osvezite zahtev.")
        if c.execute("SELECT id FROM porudzbenice WHERE zahtev_id=?",(zahtev_id,)).fetchone(): raise ValueError("Porudzbenica vec postoji.")
        p=_validan_predlog(c,z,predlog_id)
        odl=c.execute("SELECT odluka FROM odobrenja WHERE zahtev_id=? AND predlog_id=? ORDER BY id DESC LIMIT 1",(zahtev_id,predlog_id)).fetchone()
        if not odl or odl[0]!="Odobren": raise ValueError("Nema vazeceg odobrenja verzije.")
        budzet=_budzet(c)
        if p[1]>budzet: raise ValueError("Nedovoljan budzet.")
        r=c.execute("INSERT INTO porudzbenice(zahtev_id,ponuda_id,datum,predlog_id) VALUES (?,?,?,?)",
                    (zahtev_id,p[3],datetime.now().date().isoformat(),predlog_id))
        c.execute("UPDATE budzet SET iznos=? WHERE id=1",(round(budzet-p[1],2),))
        c.execute("UPDATE zahtevi SET status='Porucen' WHERE id=?",(zahtev_id,))
        _evidentiraj(c,zahtev_id,"Kreiranje porudzbenice",f"{korisnik}; ID {r.lastrowid}; predlog {predlog_id}")
        return r.lastrowid

def lista_predloga(zahtev_id):
    with baza() as c:
        return c.execute("""SELECT p.id,p.verzija,p.verzija_zahteva,p.ponuda_id,p.cena,p.rok,p.ocena,p.izvor,p.datum
                FROM predlozi p WHERE p.zahtev_id=? ORDER BY p.verzija""",(zahtev_id,)).fetchall()

def lista_proizvoda():
    with baza() as c: return c.execute("SELECT id,naziv,kolicina FROM proizvodi ORDER BY naziv").fetchall()
def dodaj_proizvod(naziv,kolicina):
    _dozvola("proizvodi")
    if not naziv.strip() or type(kolicina) is not int or kolicina<0: raise ValueError("Neispravni podaci.")
    with baza(upis=True) as c: return c.execute("INSERT INTO proizvodi(naziv,kolicina) VALUES (?,?)",(naziv.strip(),kolicina)).lastrowid
def lista_dobavljaca():
    with baza() as c: return c.execute("SELECT id,naziv,telefon,email FROM dobavljaci ORDER BY naziv").fetchall()
def dodaj_dobavljaca(naziv,telefon,email):
    _dozvola("dobavljaci")
    if not naziv.strip(): raise ValueError("Unesite naziv.")
    with baza(upis=True) as c: return c.execute("INSERT INTO dobavljaci(naziv,telefon,email) VALUES (?,?,?)",(naziv.strip(),telefon.strip(),email.strip())).lastrowid
def lista_ponuda():
    with baza() as c:
        return c.execute("""SELECT p.id,p.zahtev_id,d.naziv,p.cena,p.rok,p.verzija_zahteva,
                           CASE WHEN p.aktivna=1 AND p.verzija_zahteva=z.verzija THEN 1 ELSE 0 END
                           FROM ponude p JOIN dobavljaci d ON d.id=p.dobavljac_id JOIN zahtevi z ON z.id=p.zahtev_id
                           ORDER BY p.id DESC""").fetchall()
def lista_porudzbenica():
    with baza() as c:
        return c.execute("""SELECT n.id,n.zahtev_id,d.naziv,p.cena,n.datum,n.predlog_id
                           FROM porudzbenice n JOIN ponude p ON p.id=n.ponuda_id JOIN dobavljaci d ON d.id=p.dobavljac_id
                           ORDER BY n.id DESC""").fetchall()
def promeni_budzet(iznos):
    _dozvola("budzet")
    if type(iznos) not in (int,float) or not math.isfinite(iznos) or iznos<0: raise ValueError("Neispravan budzet.")
    with baza(upis=True) as c: c.execute("UPDATE budzet SET iznos=? WHERE id=1",(round(iznos,2),))
def lista_evidencije():
    with baza() as c: return c.execute("SELECT id,zahtev_id,aktivnost,rezultat,datum FROM evidencija_agenta ORDER BY id DESC").fetchall()
def lista_korisnika():
    _dozvola("korisnici")
    with baza() as c: return c.execute("SELECT id,korisnicko_ime,uloga,aktivan FROM korisnici ORDER BY id").fetchall()
def _hash(lozinka):
    if not isinstance(lozinka,str) or len(lozinka)<8 or len(lozinka)>500: raise ValueError("Lozinka mora imati najmanje 8 znakova.")
    salt=os.urandom(16)
    return salt.hex()+":"+hashlib.pbkdf2_hmac("sha256",lozinka.encode(),salt,600000).hex()
def kreiraj_korisnika(ime,lozinka,uloga):
    _dozvola("korisnici")
    if not ime.strip() or uloga not in DOZVOLE: raise ValueError("Unesite ime i ispravnu ulogu.")
    with baza(upis=True) as c: return c.execute("INSERT INTO korisnici(korisnicko_ime,lozinka,uloga) VALUES (?,?,?)",(ime.strip(),_hash(lozinka),uloga)).lastrowid
def promeni_korisnika(id,uloga,aktivan,lozinka=None):
    korisnik=_dozvola("korisnici")
    if uloga not in DOZVOLE or type(aktivan) is not int or aktivan not in (0,1): raise ValueError("Neispravni podaci.")
    with baza(upis=True) as c:
        r=c.execute("SELECT korisnicko_ime,uloga,aktivan FROM korisnici WHERE id=?",(id,)).fetchone()
        if not r: raise ValueError("Korisnik ne postoji.")
        if r[0]==korisnik and (uloga!=r[1] or aktivan!=1): raise ValueError("Ne mozete sebi ukinuti dozvole.")
        c.execute("UPDATE korisnici SET uloga=?,aktivan=? WHERE id=?",(uloga,aktivan,id))
        if lozinka: c.execute("UPDATE korisnici SET lozinka=? WHERE id=?",(_hash(lozinka),id))
    if r[0]!=korisnik or lozinka: ponisti_korisnika(r[0])
def upisi_metriku(zahtev_id,ishod,vreme,brojevi,detalji=""):
    korisnik=aktivni_korisnik()
    with baza(upis=True) as c:
        c.execute("""INSERT INTO izvrsavanja_agenta(zahtev_id,korisnik,ishod,vreme,pozivi,uspesni_pozivi,nepotrebni_pozivi,greske,detalji)
                  VALUES (?,?,?,?,?,?,?,?,?)""",(zahtev_id,korisnik,ishod,vreme,*brojevi,detalji))
def lista_metrika():
    with baza() as c: return c.execute("""SELECT id,zahtev_id,korisnik,ishod,vreme,pozivi,uspesni_pozivi,nepotrebni_pozivi,greske,datum
                                         FROM izvrsavanja_agenta ORDER BY id DESC""").fetchall()
