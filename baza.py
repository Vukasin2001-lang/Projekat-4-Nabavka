import sqlite3
import hashlib
import os

def inicijalizuj_bazu():
    konekcija = sqlite3.connect("nabavka.db")
    try:
        # SQLite zahteva privremeno iskljucene FK provere pri obnovi roditeljske
        # tabele. Pre commit-a proveravamo sve veze; greska vraca celu migraciju.
        konekcija.execute("PRAGMA foreign_keys = OFF")
        konekcija.execute("BEGIN IMMEDIATE")
        c = konekcija.cursor()
        c.execute("""CREATE TABLE IF NOT EXISTS proizvodi (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            naziv TEXT NOT NULL, kolicina INTEGER NOT NULL)""")
        c.execute("""CREATE TABLE IF NOT EXISTS dobavljaci (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            naziv TEXT NOT NULL, telefon TEXT, email TEXT)""")
        c.execute("""CREATE TABLE IF NOT EXISTS zahtevi (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            proizvod_id INTEGER,
            kolicina INTEGER,
            status TEXT DEFAULT 'Na cekanju',
            odobrena_ponuda_id INTEGER,
            odobrio TEXT, datum_odobrenja TEXT,
            opis TEXT DEFAULT '', obrazlozenje TEXT DEFAULT '',
            podnosilac TEXT, datum_kreiranja TEXT,
            FOREIGN KEY (proizvod_id) REFERENCES proizvodi(id),
            FOREIGN KEY (odobrena_ponuda_id) REFERENCES ponude(id))""")
        c.execute("""CREATE TABLE IF NOT EXISTS ponude (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            zahtev_id INTEGER NOT NULL, dobavljac_id INTEGER NOT NULL,
            cena REAL NOT NULL, rok INTEGER NOT NULL,
            FOREIGN KEY (zahtev_id) REFERENCES zahtevi(id),
            FOREIGN KEY (dobavljac_id) REFERENCES dobavljaci(id))""")
        c.execute("""CREATE TABLE IF NOT EXISTS budzet (
            id INTEGER PRIMARY KEY, iznos REAL NOT NULL)""")
        c.execute("INSERT OR IGNORE INTO budzet (id, iznos) VALUES (1, 100000)")
        c.execute("""CREATE TABLE IF NOT EXISTS porudzbenice (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            zahtev_id INTEGER NOT NULL UNIQUE,
            ponuda_id INTEGER NOT NULL, datum TEXT NOT NULL,
            FOREIGN KEY (zahtev_id) REFERENCES zahtevi(id),
            FOREIGN KEY (ponuda_id) REFERENCES ponude(id))""")
        c.execute("""CREATE TABLE IF NOT EXISTS korisnici (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            korisnicko_ime TEXT NOT NULL UNIQUE, lozinka TEXT NOT NULL,
            uloga TEXT NOT NULL,
            aktivan INTEGER NOT NULL DEFAULT 1 CHECK (aktivan IN (0,1)))""")
        if "aktivan" not in [r[1] for r in c.execute("PRAGMA table_info(korisnici)")]:
            c.execute("ALTER TABLE korisnici ADD COLUMN aktivan INTEGER NOT NULL DEFAULT 1 CHECK (aktivan IN (0,1))")
        korisnici = [
            ("admin", "Admin123", "Administrator"),
            ("podnosilac", "Podnosilac123", "Podnosilac"),
            ("menadzer", "Menadzer123", "Rukovodilac"),
            ("nabavka", "Nabavka123", "Finansije/Nabavka")
        ]
        for ime, lozinka, uloga in korisnici:
            if not c.execute("SELECT id FROM korisnici WHERE korisnicko_ime = ?", (ime,)).fetchone():
                salt = os.urandom(16)
                h = hashlib.pbkdf2_hmac("sha256", lozinka.encode(), salt, 600000).hex()
                c.execute("INSERT INTO korisnici (korisnicko_ime, lozinka, uloga) VALUES (?, ?, ?)",
                          (ime, salt.hex() + ":" + h, uloga))
        c.execute("UPDATE korisnici SET uloga = 'Finansije/Nabavka' WHERE uloga = 'Referent'")
        c.execute("UPDATE korisnici SET uloga = 'Rukovodilac' WHERE uloga = 'Menadzer'")
        c.execute("""CREATE TABLE IF NOT EXISTS evidencija_agenta (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            zahtev_id INTEGER NOT NULL,
            aktivnost TEXT NOT NULL, rezultat TEXT NOT NULL,
            datum TEXT DEFAULT CURRENT_TIMESTAMP)""")

        # 87.2 i 87.3: prosirenje postojece baze, bez brisanja podataka.
        kolone = [r[1] for r in c.execute("PRAGMA table_info(zahtevi)")]
        nove = {
            "odobrena_ponuda_id": "INTEGER REFERENCES ponude(id)",
            "odobrio": "TEXT",
            "datum_odobrenja": "TEXT",
            "opis": "TEXT DEFAULT ''",
            "obrazlozenje": "TEXT DEFAULT ''",
            "podnosilac": "TEXT",
            "datum_kreiranja": "TEXT"
        }
        for naziv, tip in nove.items():
            if naziv not in kolone:
                c.execute(f"ALTER TABLE zahtevi ADD COLUMN {naziv} {tip}")
        # 88: stare kolone vise ne moraju imati vrednosti dok se zahtev dopunjava.
        info = c.execute("PRAGMA table_info(zahtevi)").fetchall()
        if any(r[1] in ("proizvod_id", "kolicina") and r[3] for r in info):
            kolone = [r[1] for r in info]
            ocekivane = ["id", "proizvod_id", "kolicina", "status", "odobrena_ponuda_id",
                         "odobrio", "datum_odobrenja", "opis", "obrazlozenje",
                         "podnosilac", "datum_kreiranja"]
            if set(kolone) != set(ocekivane):
                raise ValueError("Tabela zahtevi ima dodatne kolone. Migracija je zaustavljena.")
            dodatni_objekti = c.execute("""SELECT name FROM sqlite_master
                WHERE tbl_name = 'zahtevi' AND type IN ('index', 'trigger')""").fetchall()
            if dodatni_objekti:
                raise ValueError("Tabela zahtevi ima dodatne indekse ili okidace. Migracija je zaustavljena.")
            sekvenca = c.execute("SELECT seq FROM sqlite_sequence WHERE name = 'zahtevi'").fetchone()
            c.execute("""CREATE TABLE zahtevi_nova (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                proizvod_id INTEGER, kolicina INTEGER,
                status TEXT DEFAULT 'Na cekanju',
                odobrena_ponuda_id INTEGER, odobrio TEXT, datum_odobrenja TEXT,
                opis TEXT DEFAULT '', obrazlozenje TEXT DEFAULT '',
                podnosilac TEXT, datum_kreiranja TEXT,
                FOREIGN KEY (proizvod_id) REFERENCES proizvodi(id),
                FOREIGN KEY (odobrena_ponuda_id) REFERENCES ponude(id))""")
            imena = ", ".join(ocekivane)
            c.execute(f"INSERT INTO zahtevi_nova ({imena}) SELECT {imena} FROM zahtevi")
            c.execute("DROP TABLE zahtevi")
            c.execute("ALTER TABLE zahtevi_nova RENAME TO zahtevi")
            if sekvenca:
                c.execute("INSERT INTO sqlite_sequence(name, seq) SELECT 'zahtevi', ? "
                          "WHERE NOT EXISTS (SELECT 1 FROM sqlite_sequence WHERE name = 'zahtevi')", (sekvenca[0],))
                c.execute("UPDATE sqlite_sequence SET seq = MAX(seq, ?) WHERE name = 'zahtevi'", (sekvenca[0],))

        c.execute("""CREATE TABLE IF NOT EXISTS stavke_zahteva (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            zahtev_id INTEGER NOT NULL,
            proizvod_id INTEGER NOT NULL,
            kolicina INTEGER NOT NULL CHECK (kolicina > 0),
            FOREIGN KEY (zahtev_id) REFERENCES zahtevi(id),
            FOREIGN KEY (proizvod_id) REFERENCES proizvodi(id))""")
        c.execute("""INSERT INTO stavke_zahteva (zahtev_id, proizvod_id, kolicina)
            SELECT z.id, z.proizvod_id, z.kolicina FROM zahtevi z
            WHERE z.proizvod_id IS NOT NULL AND z.kolicina > 0 AND NOT EXISTS (
                SELECT 1 FROM stavke_zahteva s WHERE s.zahtev_id = z.id
            )""")

        # Stare zavrsene zahteve ne menjamo. Nezavrseni nepotpuni zahtevi
        # idu na dopunu; eventualno staro odobrenje vise ne vazi.
        nepotpuni = c.execute("""SELECT z.id, z.status, z.odobrena_ponuda_id
            FROM zahtevi z WHERE z.status IN ('Na cekanju', 'Odobren')
            AND NOT EXISTS (SELECT 1 FROM porudzbenice n WHERE n.zahtev_id = z.id)
            AND (trim(coalesce(z.opis, '')) = ''
              OR trim(coalesce(z.obrazlozenje, '')) = ''
              OR NOT EXISTS (SELECT 1 FROM stavke_zahteva s WHERE s.zahtev_id = z.id))
            """).fetchall()
        for zahtev_id, stari_status, odobrena_ponuda in nepotpuni:
            c.execute("""UPDATE zahtevi SET status = 'Potrebna dopuna',
                       odobrena_ponuda_id = NULL, odobrio = NULL, datum_odobrenja = NULL
                       WHERE id = ?""", (zahtev_id,))
            c.execute("""INSERT INTO evidencija_agenta (zahtev_id, aktivnost, rezultat)
                VALUES (?, 'Migracija - potrebna dopuna', ?)""",
                (zahtev_id, f"Prethodni status: {stari_status}; prethodna odobrena ponuda: {odobrena_ponuda}"))

        # 89-93: verzije, odobrenja, istorija i metrika.
        def dodaj_kolonu(tabela, naziv, tip):
            if naziv not in [r[1] for r in c.execute(f"PRAGMA table_info({tabela})")]:
                c.execute(f"ALTER TABLE {tabela} ADD COLUMN {naziv} {tip}")

        dodaj_kolonu("zahtevi", "verzija", "INTEGER NOT NULL DEFAULT 1")
        dodaj_kolonu("zahtevi", "odobreni_predlog_id", "INTEGER REFERENCES predlozi(id)")
        dodaj_kolonu("ponude", "verzija_zahteva", "INTEGER NOT NULL DEFAULT 1")
        dodaj_kolonu("ponude", "aktivna", "INTEGER NOT NULL DEFAULT 1")
        dodaj_kolonu("porudzbenice", "predlog_id", "INTEGER REFERENCES predlozi(id)")
        c.execute("""CREATE TABLE IF NOT EXISTS predlozi (
            id INTEGER PRIMARY KEY AUTOINCREMENT, zahtev_id INTEGER NOT NULL,
            verzija INTEGER NOT NULL, verzija_zahteva INTEGER NOT NULL,
            ponuda_id INTEGER NOT NULL, cena REAL NOT NULL, rok INTEGER NOT NULL,
            ocena REAL NOT NULL, snimak TEXT NOT NULL, izvor TEXT NOT NULL,
            datum TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(zahtev_id, verzija),
            FOREIGN KEY(zahtev_id) REFERENCES zahtevi(id),
            FOREIGN KEY(ponuda_id) REFERENCES ponude(id))""")
        c.execute("""CREATE TABLE IF NOT EXISTS odobrenja (
            id INTEGER PRIMARY KEY AUTOINCREMENT, zahtev_id INTEGER NOT NULL,
            predlog_id INTEGER, odluka TEXT NOT NULL, korisnik TEXT NOT NULL,
            datum TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(zahtev_id) REFERENCES zahtevi(id),
            FOREIGN KEY(predlog_id) REFERENCES predlozi(id))""")
        c.execute("""CREATE TABLE IF NOT EXISTS istorija_zahteva (
            id INTEGER PRIMARY KEY AUTOINCREMENT, zahtev_id INTEGER NOT NULL,
            verzija INTEGER NOT NULL, snimak TEXT NOT NULL, korisnik TEXT,
            razlog TEXT NOT NULL, datum TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(zahtev_id, verzija),
            FOREIGN KEY(zahtev_id) REFERENCES zahtevi(id))""")
        c.execute("""CREATE TABLE IF NOT EXISTS izvrsavanja_agenta (
            id INTEGER PRIMARY KEY AUTOINCREMENT, zahtev_id INTEGER NOT NULL,
            korisnik TEXT NOT NULL, datum TEXT DEFAULT CURRENT_TIMESTAMP,
            ishod TEXT NOT NULL, vreme REAL NOT NULL, pozivi INTEGER NOT NULL,
            uspesni_pozivi INTEGER NOT NULL, nepotrebni_pozivi INTEGER NOT NULL,
            greske INTEGER NOT NULL, detalji TEXT)""")
        import json
        for z in c.execute("""SELECT id, verzija, opis, obrazlozenje, podnosilac
                FROM zahtevi WHERE NOT EXISTS (
                  SELECT 1 FROM istorija_zahteva h WHERE h.zahtev_id=zahtevi.id AND h.verzija=zahtevi.verzija)
                """).fetchall():
            stavke = c.execute("""SELECT s.proizvod_id,p.naziv,s.kolicina
                FROM stavke_zahteva s JOIN proizvodi p ON p.id=s.proizvod_id WHERE s.zahtev_id=? ORDER BY s.id""", (z[0],)).fetchall()
            snimak = {"opis": z[2] or "", "obrazlozenje": z[3] or "",
                      "stavke": [{"proizvod_id":p,"naziv":n,"kolicina":k} for p,n,k in stavke]}
            c.execute("INSERT INTO istorija_zahteva(zahtev_id,verzija,snimak,korisnik,razlog) VALUES (?,?,?,?,?)",
                      (z[0],z[1],json.dumps(snimak,ensure_ascii=False,sort_keys=True),z[4],"Pocetno stanje pri migraciji"))
        # Stara odobrenja bez tacne verzije predloga se ne koriste za novu porudzbenicu.
        for (zid,) in c.execute("""SELECT id FROM zahtevi WHERE status='Odobren'
                     AND odobreni_predlog_id IS NULL
                     AND NOT EXISTS(SELECT 1 FROM porudzbenice n WHERE n.zahtev_id=zahtevi.id)""").fetchall():
            c.execute("UPDATE zahtevi SET status='Na cekanju',odobrena_ponuda_id=NULL,odobrio=NULL,datum_odobrenja=NULL WHERE id=?", (zid,))
            c.execute("INSERT INTO evidencija_agenta(zahtev_id,aktivnost,rezultat) VALUES (?,'Potrebno novo odobrenje','Staro odobrenje nema verziju predloga')",(zid,))
        # 91: samo fiktivni demonstracioni dobavljaci, bez stvarnih kontakata.
        for i in range(1, 11):
            naziv = f"Demo dobavljac {i:02d}"
            c.execute("INSERT INTO dobavljaci(naziv,telefon,email) SELECT ?,?,? WHERE NOT EXISTS(SELECT 1 FROM dobavljaci WHERE naziv=?)",
                      (naziv,"",f"demo{i:02d}@example.invalid",naziv))

        problemi = c.execute("PRAGMA foreign_key_check").fetchall()
        if problemi:
            raise ValueError(f"Neispravne veze u bazi; migracija nije sacuvana: {problemi[:5]}")
        konekcija.commit()
        konekcija.execute("PRAGMA foreign_keys = ON")
    except Exception:
        konekcija.rollback()
        raise
    finally:
        konekcija.close()
    print("Baza podataka je uspesno kreirana i azurirana.")

if __name__ == "__main__":
    inicijalizuj_bazu()
