import math

POTREBNA_DOPUNA = "Potrebna dopuna"
DOZVOLE = {
    "Administrator": ["proizvodi", "dobavljaci", "zahtevi", "ponude", "budzet", "agent",
                      "odobravanje", "porudzbenice", "evidencija", "korisnici", "evaluacija"],
    "Podnosilac": ["zahtevi"],
    "Rukovodilac": ["agent", "odobravanje", "evidencija", "evaluacija"],
    "Finansije/Nabavka": ["proizvodi", "dobavljaci", "ponude", "budzet", "agent",
                         "porudzbenice", "evidencija", "evaluacija"]
}
def nedostaci_zahteva(z):
    nedostaci = []
    if not z["opis"].strip(): nedostaci.append("Opis zahteva")
    if not z["obrazlozenje"].strip(): nedostaci.append("Obrazlozenje nabavke")
    if not z["stavke"]: nedostaci.append("Najmanje jedna stavka (proizvod i pozitivna kolicina)")
    elif any(type(s["kolicina"]) is not int or s["kolicina"] <= 0 for s in z["stavke"]):
        nedostaci.append("Ispravna pozitivna kolicina za svaku stavku")
    return nedostaci
def prikaz_stavki(z):
    return "; ".join(f"{s['naziv']} x {s['kolicina']}" for s in z["stavke"]) or "Bez stavki"
def oznaka_zahteva(z):
    return f"{z['id']} (v{z['verzija']}) - {prikaz_stavki(z)} | {z['status']}"
def oceni_ponudu(p, ponude):
    return 100 * (0.7 * min(q[1] for q in ponude) / p[1] + 0.3 * min(q[2] for q in ponude) / p[2])
def pripremi_predlog(ponude, budzet):
    ponude = [p for p in ponude if math.isfinite(p[1]) and p[1] > 0 and p[2] > 0]
    dostupne = [p for p in ponude if p[1] <= budzet]
    if not dostupne: return None
    p = max(dostupne, key=lambda p: (oceni_ponudu(p, ponude), -p[3]))
    return p, oceni_ponudu(p, ponude)
