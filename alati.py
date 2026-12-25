# Klijentske funkcije: pozivi idu serveru, bez direktnog pristupa SQLite bazi.
from klijent import poziv
from pravila import POTREBNA_DOPUNA, nedostaci_zahteva, prikaz_stavki, oznaka_zahteva, pripremi_predlog

def _funkcija(naziv):
    def pozovi(*a,**kw): return poziv(naziv,*a,**kw)
    return pozovi

for _naziv in ("lista_proizvoda","dodaj_proizvod","lista_dobavljaca","dodaj_dobavljaca",
    "lista_zahteva","proveri_zahtev","kreiraj_zahtev","ucitaj_dopunu","dopuni_zahtev",
    "istorija","lista_predloga","lista_ponuda","dodaj_ponudu","izmeni_ponudu",
    "proveri_budzet","promeni_budzet","snimak_zahteva","pripremi_za_odobrenje",
    "odluka","lista_porudzbenica","kreiraj_porudzbenicu","analiza_zahteva",
    "lista_evidencije","lista_korisnika","kreiraj_korisnika","promeni_korisnika","lista_metrika"):
    globals()[_naziv]=_funkcija(_naziv)
