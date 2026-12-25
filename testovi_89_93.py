"""Automatska provera lokalnog HTTP servera u privremenoj bazi.
Ne koristi stvarni nabavka.db. Ollama je simulirana samo tokom testova.
Pokretanje: python testovi_89_93.py
"""
import os, sys, tempfile, threading, types, re, sqlite3, json, csv
from pathlib import Path
from contextlib import closing, contextmanager
from baza import inicijalizuj_bazu
from server import napravi_server
import klijent

rezultati=[]
greska_modela=False
def model_chat(**kw):
    if greska_modela: raise RuntimeError("Simulirana greska Ollame")
    poruke=kw["messages"]
    z=int(re.search(r"broj (\d+)",poruke[1]["content"]).group(1))
    nazivi=["proveri_zahtev","proveri_budzet","pronadji_dobavljace","pripremi_predlog"]
    n=sum(isinstance(m,dict) and m.get("role")=="tool" for m in poruke)
    if n==len(nazivi):
        return types.SimpleNamespace(message=types.SimpleNamespace(tool_calls=None,content="Analiza zavrsena."))
    naziv=nazivi[n]
    return types.SimpleNamespace(message=types.SimpleNamespace(content="",tool_calls=[
        types.SimpleNamespace(function=types.SimpleNamespace(name=naziv,
            arguments={} if naziv=="proveri_budzet" else {"zahtev_id":z}))]))
def mora_odbijanje(fn):
    try: fn()
    except (ValueError,PermissionError): return
    raise AssertionError("Ocekivano odbijanje operacije")
def prijavi(ime,lozinka):
    klijent.odjavi();return klijent.prijavi(ime,lozinka)
def poziv(n,*a):return klijent.poziv(n,*a)
def admin():prijavi("admin","Admin123")
def menadzer():prijavi("menadzer","Menadzer123")
def nabavka():prijavi("nabavka","Nabavka123")
def podnosilac():prijavi("podnosilac","Podnosilac123")
def test(n,naziv,fn):
    import time
    t=time.perf_counter()
    try:fn();status="PASS";detalji=""
    except Exception as e:status="FAIL";detalji=f"{type(e).__name__}: {e}"
    rezultati.append([n,naziv,status,round(time.perf_counter()-t,3),detalji])
    print(f"{n:02d}. {status} - {naziv} {detalji}")
    if status=="FAIL":raise AssertionError(detalji)

@contextmanager
def probno_okruzenje():
    # Na Windowsu baza i trenutni radni folder moraju biti zatvoreni
    # pre nego sto TemporaryDirectory pokusa da obrise svoje fajlove.
    pocetni=Path.cwd()
    stari_url=klijent.URL
    with tempfile.TemporaryDirectory(prefix="nabavka_test_") as d:
        server=None
        nit=None
        try:
            os.chdir(d)
            inicijalizuj_bazu();inicijalizuj_bazu()
            server=napravi_server(0)
            server.daemon_threads=False
            klijent.URL=f"http://127.0.0.1:{server.server_port}/rpc"
            nit=threading.Thread(target=server.serve_forever,daemon=True)
            nit.start()
            yield server
        finally:
            try:
                if nit is not None and nit.is_alive():
                    klijent.odjavi()
                    server.shutdown()
                    nit.join()
                if server is not None:
                    server.server_close()
            finally:
                klijent.URL=stari_url
                os.chdir(pocetni)

def glavni():
    global greska_modela
    pocetni=Path.cwd()
    pravi_ollama=sys.modules.get("ollama")
    sys.modules["ollama"]=types.SimpleNamespace(chat=model_chat)
    try:
        with probno_okruzenje() as server:
            state={}
            def t1():
                mora_odbijanje(lambda:poziv("lista_zahteva"))
                mora_odbijanje(lambda:klijent.prijavi("admin","pogresna"))
                admin();assert len(poziv("lista_dobavljaca"))>=10
            test(1,"Prijava, bez sesije odbijeno, najmanje 10 dobavljaca",t1)
            def t2():
                state["p"]=poziv("dodaj_proizvod","Papir A4",100)
                state["p2"]=poziv("dodaj_proizvod","Olovke",50)
                state["d"]=[x[0] for x in poziv("lista_dobavljaca")[:2]]
                poziv("promeni_budzet",26700.0)
            test(2,"Evidencija proizvoda i budzeta",t2)
            def t3():
                podnosilac()
                state["z"]=poziv("kreiraj_zahtev",[],"Nabavka","")
                assert poziv("proveri_zahtev",state["z"])["status"]=="Potrebna dopuna"
                mora_odbijanje(lambda:poziv("promeni_budzet",0))
                mora_odbijanje(lambda:poziv("lista_korisnika"))
            test(3,"Nepotpun zahtev i ogranicanja podnosioca",t3)
            def t4():
                menadzer();r=poziv("analiza_zahteva",state["z"])
                assert "Potrebna dopuna" in r and "Budzet nije proveren" in r
                m=poziv("lista_metrika")[0]
                assert m[3]=="AI - potrebna dopuna" and m[5]==m[6]==1
                mora_odbijanje(lambda:poziv("odluka",state["z"],"Odobren",None))
            test(4,"AI zaustavlja nepotpun zahtev; odobrenje odbijeno",t4)
            def t5():
                nabavka()
                mora_odbijanje(lambda:poziv("dodaj_ponudu",state["z"],state["d"][0],4500,2,1,True))
                mora_odbijanje(lambda:poziv("kreiraj_porudzbenicu",state["z"],None))
                mora_odbijanje(lambda:poziv("odluka",state["z"],"Odobren",None))
            test(5,"Zabrana ponuda, porucivanja i nedozvoljene uloge",t5)
            def t6():
                podnosilac()
                assert poziv("dopuni_zahtev",state["z"],[[state["p"],20],[state["p2"],10]],"Nabavka","Za rad",1)=="Na cekanju"
                assert poziv("proveri_zahtev",state["z"])["verzija"]==2
                assert len(poziv("istorija",state["z"]))==2
                mora_odbijanje(lambda:poziv("dopuni_zahtev",state["z"],[],"","",1))
            test(6,"Dopuna, verzija zahteva i odbijena zastarela izmena",t6)
            def t7():
                admin();state["tudji"]=poziv("kreiraj_zahtev",[[state["p"],1]],"Tudji zahtev","Za rad")
                podnosilac()
                assert state["tudji"] not in [x["id"] for x in poziv("lista_zahteva")]
                mora_odbijanje(lambda:poziv("proveri_zahtev",state["tudji"]))
                mora_odbijanje(lambda:poziv("ucitaj_dopunu",state["tudji"]))
            test(7,"Vlasnistvo zahteva i prava pristupa",t7)
            def t8():
                nabavka();z=state["z"];d1,d2=state["d"]
                mora_odbijanje(lambda:poziv("dodaj_ponudu",z,d1,4500,5,2,False))
                state["p1"]=poziv("dodaj_ponudu",z,d1,4500,5,2,True)
                state["p2pon"]=poziv("dodaj_ponudu",z,d2,4800,2,2,True)
            test(8,"Ponude za sve stavke; potvrda je obavezna",t8)
            def t9():
                menadzer();r=poziv("analiza_zahteva",state["z"])
                assert "95.62/100" in r and "Verzija predloga: 1" in r
                pr=poziv("lista_predloga",state["z"]);assert len(pr)==1
                state["predlog"]=pr[0][0]
                r=poziv("analiza_zahteva",state["z"])
                assert len(poziv("lista_predloga",state["z"]))==1
                assert poziv("lista_metrika")[0][6]==4
            test(9,"Cetiri AI alata, rangiranje i ponovna analiza bez duplikata predloga",t9)
            def t10():
                menadzer();z=state["z"];pr=poziv("pripremi_za_odobrenje",z,state["p2pon"],2,4800,2)
                assert pr["id"]==state["predlog"]
                poziv("odluka",z,"Odobren",pr["id"])
                assert poziv("proveri_zahtev",z)["odobreni_predlog_id"]==pr["id"]
            test(10,"Ljudsko odobrenje tacne verzije predloga",t10)
            def t11():
                podnosilac();z=state["z"]
                poziv("dopuni_zahtev",z,[[state["p"],30]],"Nabavka","Veca kolicina",2)
                assert poziv("proveri_zahtev",z)["status"]=="Na cekanju"
                nabavka()
                mora_odbijanje(lambda:poziv("kreiraj_porudzbenicu",z,state["predlog"]))
                mora_odbijanje(lambda:poziv("dodaj_ponudu",z,state["d"][0],4000,2,2,True))
                menadzer()
                mora_odbijanje(lambda:poziv("odluka",z,"Odobren",state["predlog"]))
                assert poziv("snimak_zahteva",z)[2]==[]
            test(11,"Izmena odobrenog zahteva ponistava predlog i stare ponude",t11)
            def t12():
                nabavka();z=state["z"];p3=poziv("dodaj_ponudu",z,state["d"][0],5000,2,3,True)
                menadzer();pr=poziv("pripremi_za_odobrenje",z,p3,3,5000,2)
                poziv("odluka",z,"Odobren",pr["id"])
                nabavka();p4=poziv("izmeni_ponudu",p3,5200,2,True)
                assert poziv("proveri_zahtev",z)["status"]=="Na cekanju"
                mora_odbijanje(lambda:poziv("kreiraj_porudzbenicu",z,pr["id"]))
                menadzer();mora_odbijanje(lambda:poziv("odluka",z,"Odobren",pr["id"]))
                pr2=poziv("pripremi_za_odobrenje",z,p4,3,5200,2)
                assert pr2["id"]!=pr["id"]
                poziv("odluka",z,"Odobren",pr2["id"])
                state["pr2"]=pr2["id"]
            test(12,"Izmena cene nakon odobrenja zahteva novo odobrenje",t12)
            def t13():
                nabavka();z=state["z"];n=poziv("kreiraj_porudzbenicu",z,state["pr2"])
                assert n and poziv("proveri_budzet")==21500
                mora_odbijanje(lambda:poziv("kreiraj_porudzbenicu",z,state["pr2"]))
                assert poziv("proveri_budzet")==21500
            test(13,"Porudzbenica jednom, budzet umanjen tacno jednom",t13)
            def t14():
                admin();z=state["tudji"]
                p=poziv("dodaj_ponudu",z,state["d"][0],50000,2,1,True)
                r=poziv("analiza_zahteva",z)
                assert "Nema prihvatljive ponude" in r
                mora_odbijanje(lambda:poziv("pripremi_za_odobrenje",z,p,1,50000,2))
                menadzer();poziv("odluka",z,"Odbijen",None)
                nabavka();mora_odbijanje(lambda:poziv("kreiraj_porudzbenicu",z,None))
            test(14,"Nedovoljan budzet i odbijanje zahteva",t14)
            def t15():
                global greska_modela
                admin();z=poziv("kreiraj_zahtev",[[state["p"],1]],"Rezervni tok","Za rad")
                p=poziv("dodaj_ponudu",z,state["d"][0],1000,2,1,True)
                greska_modela=True
                try:
                    r=poziv("analiza_zahteva",z)
                    assert "AI analiza nije zavrsena" in r and "ID predloga" in r
                    assert poziv("lista_metrika")[0][3]=="Rezervni postupak"
                    menadzer();pr=poziv("pripremi_za_odobrenje",z,p,1,1000,2)
                    poziv("odluka",z,"Odobren",pr["id"])
                    nabavka();poziv("kreiraj_porudzbenicu",z,pr["id"])
                    assert poziv("proveri_budzet")==20500
                finally:greska_modela=False
            test(15,"Simulirana greska modela i rucni rezervni tok",t15)
            def t16():
                admin();m=poziv("lista_metrika")
                assert any(r[3]=="Rezervni postupak" for r in m)
                assert any(r[3]=="AI - predlog" for r in m)
                assert all(r[4]>=0 for r in m)
                assert any(r[2]=="Ponisteno odobrenje" for r in poziv("lista_evidencije"))
                sa=next(x for x in poziv("lista_korisnika") if x[1]=="podnosilac")
                poziv("promeni_korisnika",sa[0],sa[2],0,None)
                mora_odbijanje(lambda:klijent.prijavi("podnosilac","Podnosilac123"))
            test(16,"Metrike, istorija odobrenja i deaktiviran nalog",t16)
            def t17():
                admin();z=poziv("kreiraj_zahtev",[[state["p"],2]],"Provera alata","Za rad")
                poziv("dodaj_ponudu",z,state["d"][0],1000,2,1,True)
                def pogresan_poziv(**kw):
                    poruke=kw["messages"]
                    broj=sum(isinstance(m,dict) and m.get("role")=="tool" for m in poruke)
                    if broj==0:
                        return types.SimpleNamespace(message=types.SimpleNamespace(content="",tool_calls=[
                            types.SimpleNamespace(function=types.SimpleNamespace(name="proveri_zahtev",arguments={"zahtev_id":z+999}))]))
                    # Nastavi ispravnim redosledom; zanemari odbijeni poziv u simulaciji.
                    if broj==1:
                        assert "Zabranjen pristup" in poruke[-1]["content"]
                    kw["messages"]=[m for i,m in enumerate(poruke) if i!=3]
                    return model_chat(**kw)
                sys.modules["ollama"].chat=pogresan_poziv
                try:
                    r=poziv("analiza_zahteva",z)
                    assert "AI agent je izvrsio sva cetiri" in r
                    met=poziv("lista_metrika")[0]
                    assert met[5:9]==[5,4,1,1],met
                    assert any(e[1]==z and e[2]=="Greska alata" for e in poziv("lista_evidencije"))
                finally:sys.modules["ollama"].chat=model_chat
            test(17,"Neispravan poziv AI alata odbijen i evidentiran; model se oporavlja",t17)
            klijent.odjavi()
            inicijalizuj_bazu()
            with closing(sqlite3.connect("nabavka.db")) as c:
                assert c.execute("SELECT COUNT(*) FROM porudzbenice").fetchone()[0]==2
                assert c.execute("SELECT iznos FROM budzet WHERE id=1").fetchone()[0]==20500
            print("Ponovljena migracija cuva porudzbenice i budzet.")
    finally:
        os.chdir(pocetni)
        if pravi_ollama is None:sys.modules.pop("ollama",None)
        else:sys.modules["ollama"]=pravi_ollama
        with open("rezultati_testova.csv","w",newline="",encoding="utf-8-sig") as f:
            w=csv.writer(f,delimiter=";");w.writerow(["ID","Test","Rezultat","Sekunde","Detalji"]);w.writerows(rezultati)
    print(f"Uspesno: {sum(r[2]=='PASS' for r in rezultati)}/{len(rezultati)}. Rezultati: rezultati_testova.csv")

if __name__=="__main__":glavni()
