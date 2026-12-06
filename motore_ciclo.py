#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
motore_ciclo.py – dati, calcoli e grafici di «Il ciclo del Sole» 1.0
© 2026 Edoardo Battistel · licenza BSD-3

Fonti (provate dalla rete di Edoardo il 6/12/2026):
  SILSO (WDC-SILSO, Royal Observatory of Belgium, Brussels, CC BY-NC 4.0): numero di macchie
  annuale dal 1700, mensile e lisciato dal 1749, emisferi dal 1992, tabella dei cicli, previsioni;
  Royal Greenwich Observatory + USAF/NOAA (D. Hathaway, solarcyclescience.com): ogni gruppo di macchie,
  giorno per giorno, dal 1874 (latitudine e area); aree mensili Nord/Sud;
  NOAA SWPC: indici osservati, previsione aggiornata del ciclo, previsione del pannello 2019, regioni di oggi;
  Wilcox Solar Observatory: campo magnetico ai poli dal 1976.
Grafici e schede in inglese; testi della finestra in italiano.
"""
import csv
import datetime as dt
import io
import json
import math
import os
import re
import shutil
import socket
import sys
import threading
import time
import urllib.error
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

VERSIONE = "1.0"
FIRMA = "© 2026 Edoardo Battistel"
AGENTE = "IlCicloDelSole/1.0 (progetto Astropy, uso personale)"
TEMPO_MAX = 30

BASE = Path.home() / "Scrivania" / "Astronomia" / "Ciclo_sole"
CACHE = BASE / "cache"
RISULTATI = BASE / "Risultati"
CAMPIONI = [Path.home() / "Claude" / "Astropy" / "programma_ciclo_sole" / "prova_fonti" / "risultati" / "campioni"]
try:
    CAMPIONI.insert(0, Path(__file__).resolve().parent.parent / "prova_fonti" / "risultati" / "campioni")
except Exception:
    pass

SILSO = "https://www.sidc.be/SILSO/DATA/"
SCS = "https://solarcyclescience.com/AR_Database/"
SWPC = "https://services.swpc.noaa.gov/json/"
ROTAZIONE = 27.2753                      # giorni, rotazione sinodica di Carrington
ANNO_FINE_GREENWICH = 1976               # dal 1977 aree USAF/NOAA × 1,4 (Hathaway)
FATTORE_NOAA = 1.4

# nome nel cache: (url, ore di validità, prefisso del campione della prova, essenziale)
FONTI = {
    "SN_y_tot_V2.0.csv": (SILSO + "SN_y_tot_V2.0.csv", 24, "A_", True),
    "SN_m_tot_V2.0.csv": (SILSO + "SN_m_tot_V2.0.csv", 24, "A_", True),
    "SN_ms_tot_V2.0.csv": (SILSO + "SN_ms_tot_V2.0.csv", 24, "A_", True),
    "SN_m_hem_V2.0.csv": (SILSO + "SN_m_hem_V2.0.csv", 24, "A_", False),
    "SN_ms_hem_V2.0.csv": (SILSO + "SN_ms_hem_V2.0.csv", 24, "A_", False),
    "EISN_current.csv": (SILSO + "EISN/EISN_current.csv", 3, "A_", False),
    "KFprediCM.txt": ("https://www.sidc.be/SILSO/FORECASTS/KFprediCM.txt", 24, "A_", False),
    "cyclesmm.html": ("https://www.sidc.be/SILSO/cyclesmm", 24 * 7, "A_", False),
    "sunspot_area.txt": (SCS + "sunspot_area.txt", 24 * 3, "B_", False),
    "sunspot_area_north.txt": (SCS + "sunspot_area_north.txt", 24 * 3, "B_", False),
    "sunspot_area_south.txt": (SCS + "sunspot_area_south.txt", 24 * 3, "B_", False),
    "observed-solar-cycle-indices.json": (SWPC + "solar-cycle/observed-solar-cycle-indices.json", 24, "D_", False),
    "predicted-solar-cycle.json": (SWPC + "solar-cycle/predicted-solar-cycle.json", 24, "D_", False),
    "solar-cycle-25-predicted.json": (SWPC + "solar-cycle/solar-cycle-25-predicted.json", 24 * 30, "D_", False),
    "solar_regions.json": (SWPC + "solar_regions.json", 3, "D_", False),
    "Polar.html": ("http://wso.stanford.edu/Polar.html", 24 * 7, "E_", False),
}
CAMPIONE_DI = {"cyclesmm.html": "A_cyclesmm"}
ZIP_G = SCS + "Greenwich:USAF:NOAA1874-2024Archive.zip"

PERIODI = {
    "Dal 1700": 1700.0,
    "Dal 1874 (catalogo delle macchie)": 1874.0,
    "Ultimi 5 cicli": "21",
    "Ultimi 2 cicli": "24",
}

NOTE_IT = [
    ("Il ciclo di undici anni",
     "Il numero di macchie sul Sole sale e scende con un periodo medio di circa 11 anni (fra 9 e 14). "
     "I cicli si contano dal 1755 (ciclo 1); quello di adesso è il ciclo 25, cominciato a dicembre 2019. "
     "Il «numero di Wolf» non conta solo le macchie: vale 10 × gruppi + macchie, ricalibrato da SILSO nel 2015 "
     "(versione 2). Il valore «lisciato» è una media mobile su 13 mesi: è quello usato per i minimi e i massimi."),
    ("Il diagramma a farfalla",
     "Ogni punto colorato è l'area occupata dalle macchie a una certa latitudine durante una rotazione del Sole "
     "(27,3 giorni). All'inizio di ogni ciclo le macchie nascono a 25–35° di latitudine, poi sempre più vicino "
     "all'equatore (legge di Spörer, la linea della latitudine media): ogni ciclo disegna due «ali». Le macchie del "
     "ciclo nuovo, ad alta latitudine, compaiono quando quelle del vecchio sono ancora vicine all'equatore. "
     "Dati: Royal Greenwich Observatory 1874–1976, poi USAF/NOAA (aree moltiplicate per 1,4 come fa Hathaway)."),
    ("Nord e Sud",
     "I due emisferi non vanno mai perfettamente insieme: spesso uno arriva al massimo un anno o due prima "
     "dell'altro. L'asimmetria (N − S)/(N + S) è positiva quando c'è più attività al Nord."),
    ("Il campo dei poli",
     "Vicino al minimo il Sole è come una calamita con due poli; durante il massimo i poli si invertono. "
     "Il campo ai poli al minimo è il miglior indizio per l'altezza del ciclo dopo: poli deboli, ciclo basso. "
     "Misure del Wilcox Solar Observatory (Stanford) dal 1976, ogni 10 giorni; la curva «filtrata» toglie "
     "l'effetto dell'inclinazione dell'asse del Sole nel corso dell'anno."),
    ("Regola di Waldmeier",
     "I cicli più alti salgono più in fretta: il tempo fra il minimo e il massimo è più breve quando il massimo è alto. "
     "Nella scheda «Cicli» ogni punto è un ciclo; il ciclo 25 è segnato a parte."),
    ("Previsioni",
     "NOAA aggiorna ogni mese la previsione del resto del ciclo (con la sua forchetta di incertezza); il pannello "
     "NOAA/NASA/ISES del 2019 aveva previsto per il ciclo 25 un massimo di 115 a luglio 2025: il ciclo è stato più "
     "alto e più anticipato. SILSO pubblica una previsione a 12–18 mesi. Il ciclo 26 dovrebbe cominciare fra il "
     "2029 e il 2032. Una previsione propria del ciclo 26 (campo dei poli, forma tipica dei cicli) arriverà nella 1.1."),
    ("Fonti e licenze",
     "Source: WDC-SILSO, Royal Observatory of Belgium, Brussels (CC BY-NC 4.0). Sunspot groups: Royal Greenwich "
     "Observatory / USAF / NOAA, database di D. Hathaway (solarcyclescience.com). NOAA Space Weather Prediction "
     "Center. Wilcox Solar Observatory polar field (J. T. Hoeksema, Stanford)."),
]


# =========================================================================== rete
_originale_gai = socket.getaddrinfo


def _solo_ipv4(host, port, family=0, *a, **k):
    """Dalla rete di Edoardo i server NASA/NOAA in IPv6 aspettano 30 s: si chiede solo IPv4."""
    if family in (0, socket.AF_UNSPEC):
        family = socket.AF_INET
    return _originale_gai(host, port, family, *a, **k)


socket.getaddrinfo = _solo_ipv4


def scarica(url, destinazione, tempo=TEMPO_MAX, limite=60 * 1024 * 1024):
    """Scarica in un file temporaneo e lo sostituisce solo se è arrivato qualcosa di sensato."""
    req = urllib.request.Request(url, headers={"User-Agent": AGENTE, "Accept-Encoding": "identity"})
    t0 = time.monotonic()
    with urllib.request.urlopen(req, timeout=tempo) as r:
        pezzi, n = [], 0
        while True:
            p = r.read(65536)
            if not p:
                break
            pezzi.append(p)
            n += len(p)
            if n > limite:
                raise IOError("file troppo grande")
            if time.monotonic() - t0 > tempo * 6:
                raise TimeoutError("scaricamento troppo lento")
    dati = b"".join(pezzi)
    if not dati:
        raise IOError("risposta vuota")
    if not str(destinazione).endswith((".html", ".zip")) and dati[:200].lstrip().lower().startswith((b"<!doctype", b"<html")):
        raise IOError("il server ha risposto con una pagina HTML invece dei dati")
    destinazione = Path(destinazione)
    destinazione.parent.mkdir(parents=True, exist_ok=True)
    tmp = destinazione.with_suffix(destinazione.suffix + ".tmp")
    tmp.write_bytes(dati)
    os.replace(tmp, destinazione)
    return len(dati), time.monotonic() - t0


def _eta_ore(p):
    try:
        return (time.time() - p.stat().st_mtime) / 3600
    except OSError:
        return 1e9


def _dal_campione(nome, prefisso, dest):
    for c in CAMPIONI:
        src = c / CAMPIONE_DI.get(nome, prefisso + nome)
        if src.exists() and src.stat().st_size > 0:
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest)
            return True
    return False


def aggiorna_dati(avvisa=print, rete=True, forza=False, cache=None):
    """Mette nel cache tutti i file che servono. Restituisce (note, errori)."""
    cache = Path(cache or CACHE)
    cache.mkdir(parents=True, exist_ok=True)
    note, errori = [], []
    for nome, (url, ore, prefisso, essenziale) in FONTI.items():
        p = cache / nome
        if not p.exists():
            _dal_campione(nome, prefisso, p)
        if rete and (forza or not p.exists() or _eta_ore(p) > ore):
            try:
                n, s = scarica(url, p)
                avvisa(f"scaricato {nome} ({n / 1e6:.2f} MB in {s:.1f} s)")
            except Exception as e:
                msg = f"{nome}: {type(e).__name__}: {str(e)[:120]}"
                if p.exists():
                    note.append(msg + " (uso la copia del " + time.strftime("%d/%m/%Y", time.localtime(p.stat().st_mtime)) + ")")
                else:
                    (errori if essenziale else note).append(msg)
                avvisa("non scaricato " + msg)
        elif not p.exists() and essenziale:
            errori.append(f"{nome}: manca (rete spenta)")
    _aggiorna_gruppi(cache / "gruppi", avvisa, rete, forza, note, errori)
    return note, errori


def _aggiorna_gruppi(cartella, avvisa, rete, forza, note, errori):
    """File annuali gAAAA.txt dal 1874 all'anno in corso (Greenwich + USAF/NOAA)."""
    cartella.mkdir(parents=True, exist_ok=True)
    oggi = dt.date.today()
    anni = list(range(1874, oggi.year + 1))
    for a in anni:                                 # prima volta: i campioni della prova di rete
        p = cartella / f"g{a}.txt"
        if p.exists() and not file_gruppi_valido(p, a):
            avvisa(f"g{a}.txt nel cache non contiene dati validi: lo riscarico")
            p.unlink()
        if not p.exists():
            _dal_campione(f"g{a}.txt", "B_", p)
    mancanti = [a for a in anni if not (cartella / f"g{a}.txt").exists()]
    if not rete:
        if mancanti:
            note.append(f"gruppi di macchie: mancano {len(mancanti)} anni (rete spenta)")
        return
    vecchi = [a for a in mancanti if a <= 2024]
    if len(vecchi) > 3:
        avvisa(f"scarico l'archivio dei gruppi di macchie 1874–2024 (5,6 MB)…")
        try:
            zp = cartella / "archivio_1874_2024.zip"
            n, s = scarica(ZIP_G, zp, tempo=60)
            # Gli ZIP fatti su un Mac hanno anche __MACOSX/._gAAAA.txt (metadati binari, non dati): vanno
            # saltati, se no sovrascrivono gli anni veri (autotest del 6/12: «194 anni estratti» su 151).
            scelti = {}
            with zipfile.ZipFile(zp) as z:
                for info in z.infolist():
                    base = info.filename.replace("\\", "/").split("/")[-1]
                    if "__MACOSX" in info.filename or base.startswith(".") or info.is_dir():
                        continue
                    m = re.fullmatch(r"g(\d{4})\.txt", base)
                    if m and int(m.group(1)) in vecchi:
                        a = int(m.group(1))
                        if a not in scelti or info.file_size > scelti[a].file_size:
                            scelti[a] = info
                for a, info in scelti.items():
                    (cartella / f"g{a}.txt").write_bytes(z.read(info))
            estratti = len(scelti)
            zp.unlink(missing_ok=True)
            avvisa(f"archivio dei gruppi: {estratti} anni estratti ({n / 1e6:.1f} MB in {s:.0f} s)")
        except Exception as e:
            avvisa(f"archivio ZIP non usato ({type(e).__name__}: {str(e)[:80]}): scarico anno per anno")
    da_fare = [a for a in anni if not (cartella / f"g{a}.txt").exists()]
    for a in (oggi.year - 1, oggi.year):           # gli anni recenti cambiano: si rinfrescano
        p = cartella / f"g{a}.txt"
        if a not in da_fare and (forza or _eta_ore(p) > 24 * 3):
            da_fare.append(a)
    if not da_fare:
        return
    avvisa(f"scarico {len(da_fare)} file annuali dei gruppi di macchie…")

    def uno(a):
        try:
            scarica(f"{SCS}g{a}.txt", cartella / f"g{a}.txt")
            return a, None
        except Exception as e:
            return a, f"{type(e).__name__}: {str(e)[:80]}"
    persi, vecchi_usati = [], []
    with ThreadPoolExecutor(4) as ex:
        for a, err in ex.map(uno, sorted(da_fare)):
            if err:
                (vecchi_usati if (cartella / f"g{a}.txt").exists() else persi).append((a, err))
    # non bloccanti: senza qualche anno la farfalla ha solo un buco
    if vecchi_usati:
        note.append(f"gruppi di macchie: {len(vecchi_usati)} anni recenti non aggiornati, uso le copie vecchie "
                    f"({vecchi_usati[0][1]})")
    if persi:
        note.append(f"gruppi di macchie: {len(persi)} anni non scaricati, da {persi[0][0]} a {persi[-1][0]} "
                    f"({persi[0][1]})")


def file_gruppi_valido(p, anno):
    """Un gAAAA.txt vero comincia con l'anno (es. «1874 5 1.000 …»); i metadati del Mac no."""
    try:
        inizio = Path(p).read_bytes()[:400].decode("ascii", errors="replace").lstrip()
    except OSError:
        return False
    return inizio.startswith(str(anno))


# =========================================================================== lettura
def anno_decimale(y, m, d=None, frazione=0.0):
    if d is None:                       # mese: al centro del mese, come SILSO
        return y + (m - 0.5) / 12.0
    inizio = dt.date(y, 1, 1).toordinal()
    giorni = 366 if (y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)) else 365
    return y + (dt.date(y, m, d).toordinal() - inizio + frazione) / giorni


def da_anno_decimale(t):
    y = int(math.floor(t))
    giorni = 366 if (y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)) else 365
    return dt.date(y, 1, 1) + dt.timedelta(days=(t - y) * giorni)


def mese_anno(t, lingua="it"):
    d = da_anno_decimale(t)
    mesi = ("gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic") if lingua == "it" else \
        ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
    return f"{mesi[d.month - 1]} {d.year}"


def leggi_silso(testo):
    righe = []
    for r in testo.splitlines():
        r = r.strip()
        if not r or not r[0].isdigit():
            continue
        try:
            righe.append([float(x) for x in r.split(";") if x.strip() != ""])
        except ValueError:
            continue
    n = min(len(x) for x in righe) if righe else 0
    return np.array([x[:n] for x in righe], dtype=float)


def leggi_tabella_cicli(html):
    """Tabella SILSO dei minimi e massimi lisciati (pagina cyclesmm)."""
    testo = re.sub(r"<[^>]+>", "\n", html)
    cicli = []
    for r in testo.splitlines():
        m = re.match(r"\s*(\d{1,2})\s+(\d{4})\s+(\d{1,2})\s+([\d.]+)(?:\s+(\d{4})\s+(\d{1,2})\s+([\d.]+))?", r)
        if not m:
            continue
        n = int(m.group(1))
        c = {"n": n, "min_t": anno_decimale(int(m.group(2)), int(m.group(3))), "min_sn": float(m.group(4))}
        if m.group(5):
            c["max_t"] = anno_decimale(int(m.group(5)), int(m.group(6)))
            c["max_sn"] = float(m.group(7))
        if 1 <= n <= 40 and (not cicli or n == cicli[-1]["n"] + 1):
            cicli.append(c)
    return cicli


def trova_minimi(t, sn, distanza_mesi=84):
    """Minimi del numero lisciato: punto più basso in una finestra di ±distanza_mesi/2 (serve all'autotest
    per controllare la tabella SILSO e come ripiego se la tabella non c'è)."""
    ok = sn >= 0
    t, sn = t[ok], sn[ok]
    w = distanza_mesi // 2
    minimi = []
    for i in range(len(sn)):
        a, b = max(0, i - w), min(len(sn), i + w + 1)
        if b - a < w and i > len(sn) - w:          # ultimi mesi: non si può ancora dire
            continue
        if sn[i] == sn[a:b].min() and (not minimi or t[i] - minimi[-1][0] > 5):
            minimi.append((t[i], sn[i]))
    return minimi


def leggi_gruppi(cartella):
    """Tutti i gAAAA.txt → array (giorno ordinale, latitudine, area corretta in milionesimi dell'emisfero)
    e giorni osservati. Dal 1977 le aree USAF/NOAA × 1,4 (come Hathaway)."""
    giorni_tutti, gg, lat, area = set(), [], [], []
    anni = []
    for p in sorted(Path(cartella).glob("g[0-9][0-9][0-9][0-9].txt")):
        anno = int(p.stem[1:])
        if not file_gruppi_valido(p, anno):
            continue
        anni.append(anno)
        fattore = FATTORE_NOAA if anno > ANNO_FINE_GREENWICH else 1.0
        for r in p.read_text(errors="replace").splitlines():
            if len(r) < 44 or not r[:4].isdigit():
                continue
            try:
                g = dt.date(int(r[0:4]), int(r[4:6]), int(r[6:8])).toordinal()
            except ValueError:
                continue
            giorni_tutti.add(g)
            if len(r) < 68:
                continue
            try:
                a = float(r[40:44])
                la = float(r[63:68])
            except ValueError:
                continue
            if a <= 0 or abs(la) > 60:
                continue
            gg.append(g)
            lat.append(la)
            area.append(a * fattore)
    return {"giorno": np.array(gg, dtype=np.int64), "lat": np.array(lat), "area": np.array(area),
            "giorni_osservati": np.array(sorted(giorni_tutti), dtype=np.int64), "anni": anni}


def ordinale_in_anno(g):
    """Giorno ordinale (array) → anno decimale."""
    g = np.asarray(g, dtype=float)
    base = dt.date(1, 1, 1).toordinal()
    # approssimazione buona al giorno: 365,2425 giorni per anno a partire dal 1 gennaio dell'anno 1
    return 1.0 + (g - base) / 365.2425


def farfalla(gr, passo_lat=1.0, lat_max=50.0):
    """Griglia del diagramma a farfalla: per ogni rotazione di 27,2753 giorni e ogni fascia di latitudine,
    l'area media giornaliera delle macchie (milionesimi dell'emisfero). Anche la latitudine media
    pesata con l'area, Nord e Sud (legge di Spörer)."""
    if len(gr["giorno"]) == 0:
        return None
    g0 = int(gr["giorni_osservati"].min())
    rot = ((gr["giorno"] - g0) / ROTAZIONE).astype(int)
    rot_oss = ((gr["giorni_osservati"] - g0) / ROTAZIONE).astype(int)
    nrot = int(max(rot.max(), rot_oss.max())) + 1
    giorni_per_rot = np.bincount(rot_oss, minlength=nrot).astype(float)
    bordi = np.arange(-lat_max, lat_max + passo_lat / 2, passo_lat)
    nb = len(bordi) - 1
    ib = np.clip(((gr["lat"] + lat_max) / passo_lat).astype(int), 0, nb - 1)
    somma = np.zeros((nb, nrot))
    np.add.at(somma, (ib, rot), gr["area"])
    with np.errstate(invalid="ignore", divide="ignore"):
        griglia = somma / giorni_per_rot[None, :]
    griglia[:, giorni_per_rot == 0] = np.nan
    t_rot = ordinale_in_anno(g0 + (np.arange(nrot) + 0.5) * ROTAZIONE)
    t_bordi = ordinale_in_anno(g0 + np.arange(nrot + 1) * ROTAZIONE)
    # latitudine media pesata (Spörer)
    medie = {}
    for emi, segno in (("N", 1), ("S", -1)):
        sel = (gr["lat"] * segno) > 0
        w = np.bincount(rot[sel], weights=gr["area"][sel], minlength=nrot)
        wl = np.bincount(rot[sel], weights=gr["area"][sel] * np.abs(gr["lat"][sel]), minlength=nrot)
        with np.errstate(invalid="ignore", divide="ignore"):
            m = wl / w
        m[w < 30 * np.maximum(giorni_per_rot, 1)] = np.nan       # rotazioni quasi senza macchie
        medie[emi] = media_mobile_nan(m, 7)
    area_rot = np.nansum(griglia, axis=0)
    return {"griglia": griglia, "t": t_rot, "t_bordi": t_bordi, "lat_bordi": bordi,
            "lat_media_N": medie["N"], "lat_media_S": medie["S"], "area_tot": area_rot,
            "giorni": giorni_per_rot}


def media_mobile_nan(x, n):
    x = np.asarray(x, dtype=float)
    ok = np.isfinite(x)
    k = np.ones(n)
    s = np.convolve(np.where(ok, x, 0.0), k, mode="same")
    c = np.convolve(ok.astype(float), k, mode="same")
    with np.errstate(invalid="ignore", divide="ignore"):
        r = s / c
    r[c < n / 2] = np.nan
    return r


def lisciato_13(x):
    """Media mobile su 13 mesi con i due estremi a peso 1/2 (come SILSO)."""
    x = np.asarray(x, dtype=float)
    k = np.ones(13)
    k[0] = k[-1] = 0.5
    k /= 12.0
    ok = np.isfinite(x)
    s = np.convolve(np.where(ok, x, 0.0), k, mode="same")
    c = np.convolve(ok.astype(float), k, mode="same")
    with np.errstate(invalid="ignore", divide="ignore"):
        r = s / c
    r[:6] = np.nan
    r[-6:] = np.nan
    r[c < 0.99] = np.nan
    return r


def leggi_aree_mensili(testo):
    t, a = [], []
    for r in testo.splitlines():
        p = r.split()
        if len(p) >= 3 and p[0].isdigit():
            try:
                t.append(anno_decimale(int(p[0]), int(p[1])))
                a.append(float(p[2]))
            except ValueError:
                pass
    return np.array(t), np.array(a)


def leggi_polare(html):
    testo = re.sub(r"<[^>]+>", "", html)
    righe = []
    patt = re.compile(r"(\d{4}):(\d\d):(\d\d)_\S+\s+(\S+)N\s+(\S+)S\s+(\S+)Avg\s+20nhz filt:\s+(\S+)Nf\s+(\S+)Sf\s+(\S+)Avgf")

    def num(s):
        try:
            return float(s)
        except ValueError:
            return np.nan
    for m in patt.finditer(testo):
        t = anno_decimale(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        righe.append([t] + [num(m.group(i)) for i in range(4, 10)])
    a = np.array(righe) if righe else np.zeros((0, 7))
    if len(a):
        ok = np.isfinite(a[:, 1:]).any(axis=1)
        a = a[ok]
    return a          # t, N, S, media, N filtrato, S filtrato, media filtrata (microtesla)


def leggi_previsione_silso(testo):
    r = []
    for riga in testo.splitlines():
        m = re.match(r"\s*\d{4}\s+\d{1,2}\s+([\d.]+)\s*:\s*([\d.]+)\s+([\d.]+)", riga)
        if m:
            r.append([float(m.group(1)), float(m.group(2)), float(m.group(3))])
    return np.array(r) if r else np.zeros((0, 3))


def leggi_eisn(testo):
    ultimo = None
    for r in testo.splitlines():
        p = [x.strip() for x in r.split(",")]
        if len(p) >= 5 and p[0].isdigit():
            try:
                ultimo = (dt.date(int(p[0]), int(p[1]), int(p[2])), float(p[4]))
            except ValueError:
                pass
    return ultimo


class Dati:
    """Tutto quello che serve ai grafici, letto dal cache."""

    def __init__(self, cache=None, avvisa=print):
        c = Path(cache or CACHE)
        self.cache = c
        self.note = []

        def testo(nome):
            p = c / nome
            return p.read_text(encoding="utf-8", errors="replace") if p.exists() else None
        # --- SILSO
        y = leggi_silso(testo("SN_y_tot_V2.0.csv") or "")
        self.anno_t, self.anno_sn = y[:, 0], y[:, 1]
        m = leggi_silso(testo("SN_m_tot_V2.0.csv") or "")
        self.mese_t, self.mese_sn = m[:, 2], np.where(m[:, 3] >= 0, m[:, 3], np.nan)
        self.mese_provvisorio = m[:, -1] == 0
        ms = leggi_silso(testo("SN_ms_tot_V2.0.csv") or "")
        self.lisc_t, self.lisc_sn = ms[:, 2], np.where(ms[:, 3] >= 0, ms[:, 3], np.nan)
        h = testo("SN_m_hem_V2.0.csv")
        self.emi = leggi_silso(h) if h else None              # anno, mese, dec, tot, N, S, ...
        e = testo("EISN_current.csv")
        self.eisn = leggi_eisn(e) if e else None
        p = testo("KFprediCM.txt")
        self.prev_silso = leggi_previsione_silso(p) if p else np.zeros((0, 3))
        # --- cicli: tabella SILSO, con ripiego sui minimi trovati qui
        html = testo("cyclesmm.html")
        self.cicli = leggi_tabella_cicli(html) if html else []
        if len(self.cicli) < 20:
            self.note.append("tabella SILSO dei cicli non disponibile: minimi calcolati dal programma")
            self.cicli = [{"n": i + 1, "min_t": t, "min_sn": s}
                          for i, (t, s) in enumerate(x for x in trova_minimi(self.lisc_t, np.nan_to_num(self.lisc_sn, nan=-1))
                                                      if x[0] > 1750)]
        self._completa_cicli()
        # --- NOAA
        self.noaa_prev = None
        self.panel2019 = None
        self.regioni = []
        self.data_regioni = None
        j = testo("predicted-solar-cycle.json")
        if j:
            try:
                v = json.loads(j)
                self.noaa_prev = np.array([[anno_decimale(int(x["time-tag"][:4]), int(x["time-tag"][5:7])),
                                            x["predicted_ssn"], x.get("low_ssn", np.nan), x.get("high_ssn", np.nan)]
                                           for x in v])
            except Exception as ex:
                self.note.append(f"previsione NOAA non letta: {ex}")
        j = testo("solar-cycle-25-predicted.json")
        if j:
            try:
                v = json.loads(j)
                self.panel2019 = np.array([[anno_decimale(int(x["time_tag"][:4]), int(x["time_tag"][5:7])),
                                            x["smoothed_ssn"]] for x in v])
            except Exception as ex:
                self.note.append(f"previsione 2019 non letta: {ex}")
        j = testo("solar_regions.json")
        if j:
            try:
                v = json.loads(j)
                ultima = max(x["observed_date"] for x in v)
                self.data_regioni = dt.date.fromisoformat(ultima)
                self.regioni = [x for x in v if x["observed_date"] == ultima and x.get("latitude") is not None]
            except Exception as ex:
                self.note.append(f"regioni NOAA non lette: {ex}")
        # --- aree Nord/Sud (Hathaway, mensili)
        self.area_t = self.area_N = self.area_S = self.area_tot = None
        an, as_, at = testo("sunspot_area_north.txt"), testo("sunspot_area_south.txt"), testo("sunspot_area.txt")
        if an and as_:
            tn, n = leggi_aree_mensili(an)
            ts, s = leggi_aree_mensili(as_)
            k = min(len(n), len(s))
            self.area_t, self.area_N, self.area_S = tn[:k], n[:k], s[:k]
        if at:
            self.area_tot_t, self.area_tot = leggi_aree_mensili(at)
        # --- campo dei poli
        pol = testo("Polar.html")
        self.polare = leggi_polare(pol) if pol else np.zeros((0, 7))
        # --- gruppi di macchie e farfalla
        avvisa("leggo i gruppi di macchie dal 1874…")
        self.gruppi = leggi_gruppi(c / "gruppi")
        self.farfalla = farfalla(self.gruppi)
        if self.gruppi["anni"]:
            mancano = sorted(set(range(1874, max(self.gruppi["anni"]) + 1)) - set(self.gruppi["anni"]))
            if mancano:
                self.note.append(f"gruppi di macchie: mancano {len(mancano)} anni ({mancano[0]}…{mancano[-1]})")
        avvisa(f"letti {len(self.gruppi['lat'])} gruppi-giorno, {len(self.cicli)} cicli")

    # ------------------------------------------------------------------ cicli
    def _completa_cicli(self):
        t, s = self.lisc_t, self.lisc_sn
        for i, c in enumerate(self.cicli):
            fine = self.cicli[i + 1]["min_t"] if i + 1 < len(self.cicli) else None
            c["fine_t"] = fine
            c["completo"] = fine is not None
            if "max_t" not in c:
                sel = (t >= c["min_t"]) & np.isfinite(s) & ((t < fine) if fine else True)
                if sel.any():
                    j = np.argmax(np.where(sel, s, -1))
                    c["max_t"], c["max_sn"] = float(t[j]), float(s[j])
                    # massimo «passato» se dopo ci sono almeno 18 mesi di lisciato più basso
                    c["max_sicuro"] = bool((t[sel] > t[j] + 1.5).any())
                    c["max_calcolato"] = True
            c["salita"] = c["max_t"] - c["min_t"] if "max_t" in c else None
            c["durata"] = (fine - c["min_t"]) if fine else None

    def ciclo_attuale(self):
        return self.cicli[-1]

    def curva_ciclo(self, c):
        """Numero lisciato del ciclo in funzione dei mesi dal minimo."""
        t, s = self.lisc_t, self.lisc_sn
        sel = (t >= c["min_t"] - 1e-6) & ((t < c["fine_t"] - 1e-6) if c.get("fine_t") else True) & np.isfinite(s)
        return (t[sel] - c["min_t"]) * 12.0, s[sel]

    def confronto(self, n_simili=3):
        """Media e dispersione dei cicli completi, e i cicli più simili al ciclo in corso."""
        mesi = np.arange(0, 181)
        tab = np.full((len(self.cicli), len(mesi)), np.nan)
        for i, c in enumerate(self.cicli):
            x, y = self.curva_ciclo(c)
            k = np.round(x).astype(int)
            ok = (k >= 0) & (k < len(mesi))
            tab[i, k[ok]] = y[ok]
        completi = [i for i, c in enumerate(self.cicli) if c["completo"]]
        with np.errstate(all="ignore"):
            import warnings
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", RuntimeWarning)
                media = np.nanmean(tab[completi], axis=0)
                sd = np.nanstd(tab[completi], axis=0)
                quanti = np.sum(np.isfinite(tab[completi]), axis=0)
        media[quanti < 5] = np.nan
        sd[quanti < 5] = np.nan
        att = tab[-1]
        n = int(np.sum(np.isfinite(att)))
        distanze = []
        for i in completi:
            ok = np.isfinite(att) & np.isfinite(tab[i])
            if ok.sum() >= max(12, n * 0.8):
                distanze.append((float(np.sqrt(np.mean((tab[i, ok] - att[ok]) ** 2))), self.cicli[i]["n"], i))
        distanze.sort()
        return {"mesi": mesi, "tabella": tab, "media": media, "sd": sd, "mesi_attuale": n,
                "simili": distanze[:n_simili], "completi": completi}

    def asimmetria(self):
        if self.area_t is None:
            return None
        n, s = lisciato_13(self.area_N), lisciato_13(self.area_S)
        with np.errstate(invalid="ignore", divide="ignore"):
            a = (n - s) / (n + s)
        a[(n + s) < 50] = np.nan
        return self.area_t, n, s, a

    def ultimo_mese(self):
        ok = np.isfinite(self.mese_sn)
        return float(self.mese_t[ok][-1]), float(self.mese_sn[ok][-1])

    def ultimo_lisciato(self):
        ok = np.isfinite(self.lisc_sn)
        return float(self.lisc_t[ok][-1]), float(self.lisc_sn[ok][-1])

    def inizio_periodo(self, periodo):
        v = PERIODI.get(periodo, 1700.0)
        if isinstance(v, str):
            c = next((x for x in self.cicli if x["n"] == int(v)), None)
            return (c["min_t"] - 0.5) if c else 1976.0
        return v

    def riassunto(self, lingua="it"):
        """Poche righe per la colonna (it) o per la scheda PDF (en)."""
        c = self.ciclo_attuale()
        tm, sm = self.ultimo_mese()
        tl, sl = self.ultimo_lisciato()
        nf = lambda x, d=1: (f"{x:.{d}f}".replace(".", ",") if lingua == "it" else f"{x:.{d}f}")
        r = []
        if lingua == "it":
            r.append(f"Ciclo {c['n']}: minimo a {mese_anno(c['min_t'])} ({nf(c['min_sn'])}).")
            if c.get("max_t"):
                agg = "" if c.get("max_sicuro", True) else " (forse non ancora finito)"
                r.append(f"Massimo lisciato: {nf(c['max_sn'])} a {mese_anno(c['max_t'])}{agg}, "
                         f"{nf(c['salita'])} anni dopo il minimo.")
            r.append(f"Ultimo mese: {nf(sm)} ({mese_anno(tm)}); ultimo lisciato: {nf(sl)} ({mese_anno(tl)}).")
            if self.eisn:
                r.append(f"Stima di oggi (EISN, {self.eisn[0].strftime('%d/%m')}): {self.eisn[1]:.0f}.")
            if self.regioni:
                lat = [x["latitude"] for x in self.regioni]
                r.append(f"Regioni attive il {self.data_regioni.strftime('%d/%m')}: {len(self.regioni)} "
                         f"(latitudini da {min(lat):+d}° a {max(lat):+d}°).")
            if len(self.polare):
                p = self.polare[-1]
                r.append(f"Campo dei poli ({mese_anno(p[0])}): Nord {p[4]:+.0f}, Sud {p[5]:+.0f} µT – "
                         + ("poli già invertiti." if p[4] < 0 < p[5] else "poli non ancora invertiti."))
        else:
            r.append(f"Cycle {c['n']}: minimum {mese_anno(c['min_t'], 'en')} (SN {nf(c['min_sn'])}).")
            if c.get("max_t"):
                r.append(f"Smoothed maximum: {nf(c['max_sn'])} in {mese_anno(c['max_t'], 'en')}, "
                         f"{nf(c['salita'])} years after minimum" + ("" if c.get("max_sicuro", True) else " (provisional)") + ".")
            r.append(f"Last month: {nf(sm)} ({mese_anno(tm, 'en')}); last smoothed value: {nf(sl)} ({mese_anno(tl, 'en')}).")
            if len(self.polare):
                p = self.polare[-1]
                r.append(f"Polar field ({mese_anno(p[0], 'en')}): North {p[4]:+.0f} µT, South {p[5]:+.0f} µT"
                         + (" – polarity reversal of cycle 25 completed." if p[4] < 0 < p[5] else "."))
        return r


# =========================================================================== grafici (in inglese)
ORO = "#d97706"
BLU = "#1d4ed8"
ROSSO = "#b91c1c"
GRIGIO = "#6b7280"
VERDE = "#047857"
VIOLA = "#7c3aed"


def _nota(fig, testo):
    """Nota delle fonti in basso a sinistra, in una striscia riservata (con constrained_layout le note
    finivano sopra il titolo dell'asse x)."""
    from matplotlib import rcParams
    alto = max(fig.get_figheight(), 1.0)
    striscia = min(0.08, 2.2 * rcParams["font.size"] * 0.69 / 72 / alto)
    motore = fig.get_layout_engine()
    if motore is not None and hasattr(motore, "set"):
        try:
            motore.set(rect=(0, striscia, 1, 1 - striscia))
        except Exception:
            pass
    fig.text(0.005, 0.004, testo, fontsize="x-small", color=GRIGIO, ha="left", va="bottom")


def _firma(fig):
    fig.text(0.995, 0.004, FIRMA, ha="right", va="bottom", fontsize="x-small", color=GRIGIO, alpha=0.8)


def _bande_cicli(ax, d, t0, t1, numeri=True, y_testo=None):
    for i, c in enumerate(d.cicli):
        a = c["min_t"]
        b = c["fine_t"] or t1
        if b < t0 or a > t1:
            continue
        if i % 2 == 0:
            ax.axvspan(max(a, t0), min(b, t1), color="#f3f4f6", zorder=0, lw=0)
        if numeri and c.get("max_t") and t0 <= c["max_t"] <= t1:
            y = y_testo if y_testo is not None else c["max_sn"]
            ax.annotate(str(c["n"]), (c["max_t"], y), xytext=(0, 4), textcoords="offset points",
                        ha="center", va="bottom", fontsize="small", color="#374151", fontweight="bold")


def disegna_numero(fig, d, periodo="Dal 1700", previsioni=True):
    t0 = d.inizio_periodo(periodo)
    t1 = max(dt.date.today().year + 1.0, (d.noaa_prev[-1, 0] + 0.2) if (previsioni and d.noaa_prev is not None) else 0)
    ax = fig.add_subplot(111)
    lungo = (t1 - t0) > 80
    if lungo:
        sel = d.anno_t >= t0
        ax.bar(d.anno_t[sel], d.anno_sn[sel], width=0.9, color="#fcd34d", edgecolor="none", label="Yearly mean", zorder=1)
    sel = d.mese_t >= t0
    ax.plot(d.mese_t[sel], d.mese_sn[sel], color="#9ca3af", lw=0.5 if lungo else 0.9, label="Monthly mean", zorder=2)
    sel = d.lisc_t >= t0
    ax.plot(d.lisc_t[sel], d.lisc_sn[sel], color=ROSSO, lw=1.6, label="13-month smoothed", zorder=3)
    if previsioni:
        if d.noaa_prev is not None and len(d.noaa_prev):
            p = d.noaa_prev
            ax.fill_between(p[:, 0], p[:, 2], p[:, 3], color=BLU, alpha=0.18, lw=0, zorder=2)
            ax.plot(p[:, 0], p[:, 1], color=BLU, lw=1.4, ls="--", label="NOAA SWPC prediction", zorder=3)
        if len(d.prev_silso):
            p = d.prev_silso
            ax.errorbar(p[:, 0], p[:, 1], yerr=p[:, 2], fmt="o", ms=2.5, color=VERDE, lw=0.8,
                        label="SILSO forecast (combined)", zorder=4)
        if d.panel2019 is not None and t0 > 1900:
            p = d.panel2019
            sel = p[:, 0] <= t1
            ax.plot(p[sel, 0], p[sel, 1], color=VIOLA, lw=1.0, ls=":", label="2019 panel prediction (cycle 25)")
    ymax = np.nanmax(d.mese_sn[d.mese_t >= t0]) if (d.mese_t >= t0).any() else 300
    ax.set_xlim(t0, t1)
    ax.set_ylim(0, ymax * 1.12)
    _bande_cicli(ax, d, t0, t1)
    tm, sm = d.ultimo_mese()
    ax.set_title(f"International sunspot number (SILSO V2.0), {int(t0)}–{da_anno_decimale(tm).year}"
                 f" – last month {sm:.1f} ({mese_anno(tm, 'en')})", fontsize="medium")
    ax.set_xlabel("Year")
    ax.set_ylabel("Sunspot number")
    ax.legend(loc="upper left", fontsize="small", ncol=2 if lungo else 1, framealpha=0.9)
    ax.grid(alpha=0.25)
    _nota(fig, "Source: WDC-SILSO, Royal Observatory of Belgium, Brussels; NOAA SWPC. Numbers = solar cycles.")


def disegna_farfalla(fig, d, periodo="Dal 1874 (catalogo delle macchie)", spoerer=True, oggi=True):
    from matplotlib.colors import LogNorm
    f = d.farfalla
    if f is None:
        ax = fig.add_subplot(111)
        ax.text(0.5, 0.5, "No sunspot group data yet", ha="center", va="center", transform=ax.transAxes)
        return
    t0 = max(d.inizio_periodo(periodo), float(f["t_bordi"][0]))
    t1 = dt.date.today().year + (dt.date.today().timetuple().tm_yday / 365.25) + 0.3
    gs = fig.add_gridspec(2, 1, height_ratios=(3.0, 1.0))
    ax = fig.add_subplot(gs[0])
    ax2 = fig.add_subplot(gs[1], sharex=ax)
    g = np.where(np.isfinite(f["griglia"]) & (f["griglia"] > 0), f["griglia"], np.nan)
    sel = (f["t_bordi"][1:] >= t0)
    i0 = int(np.argmax(sel)) if sel.any() else 0
    im = ax.pcolormesh(f["t_bordi"][i0:], f["lat_bordi"], g[:, i0:], cmap="inferno_r",
                       norm=LogNorm(vmin=1, vmax=max(10, np.nanpercentile(g, 99.7))), shading="flat", rasterized=True)
    cb = fig.colorbar(im, ax=ax, pad=0.01, fraction=0.03)
    cb.set_label("Spot area per 1° strip\n(µhem per day)", fontsize="small")
    if spoerer:
        ax.plot(f["t"], f["lat_media_N"], color="#0ea5e9", lw=1.0, label="Mean latitude (Spörer's law)")
        ax.plot(f["t"], -f["lat_media_S"], color="#0ea5e9", lw=1.0)
    if oggi and d.regioni:
        td = anno_decimale(d.data_regioni.year, d.data_regioni.month, d.data_regioni.day)
        lat = np.array([x["latitude"] for x in d.regioni], dtype=float)
        ar = np.array([x.get("area") or 10 for x in d.regioni], dtype=float)
        ax.scatter(np.full(len(lat), td), lat, s=12 + np.sqrt(ar) * 3, marker="*", color="#16a34a",
                   edgecolor="black", lw=0.4, zorder=5, label=f"NOAA active regions {d.data_regioni.isoformat()}")
    for c in d.cicli:
        if t0 <= c["min_t"] <= t1:
            ax.axvline(c["min_t"], color=GRIGIO, lw=0.6, ls="--")
            ax2.axvline(c["min_t"], color=GRIGIO, lw=0.6, ls="--")
            ax.text(c["min_t"] + 0.15, 47, str(c["n"]), fontsize="x-small", color="#374151", va="top")
    ax.axhline(0, color=GRIGIO, lw=0.4)
    ax.set_ylim(-50, 50)
    ax.set_ylabel("Latitude (°)")
    ax.set_title("Butterfly diagram of sunspot groups (RGO 1874–1976, USAF/NOAA since 1977 ×1.4)", fontsize="medium")
    if spoerer or (oggi and d.regioni):
        ax.legend(loc="lower left", fontsize="x-small", framealpha=0.85)
    plt_t = f["t"] >= t0
    ax2.fill_between(f["t"][plt_t], 0, f["area_tot"][plt_t] / 1000.0, color=ORO, lw=0, step="mid")
    ax2.set_ylabel("Area\n(1000 µhem)")
    ax2.set_xlabel("Year")
    ax2.set_ylim(bottom=0)
    ax2.grid(alpha=0.25)
    ax.set_xlim(t0, t1)
    ax.tick_params(labelbottom=False)
    _nota(fig, "Data: Royal Greenwich Observatory, USAF/NOAA (D. Hathaway, solarcyclescience.com); NOAA SWPC.")


def disegna_emisferi(fig, d, periodo="Dal 1874 (catalogo delle macchie)"):
    asi = d.asimmetria()
    t0 = max(d.inizio_periodo(periodo), 1874.0)
    t1 = dt.date.today().year + 1.0
    n_pann = 3 if len(d.polare) else 2
    axs = fig.subplots(n_pann, 1, sharex=True, gridspec_kw={"height_ratios": (2, 1, 1.4)[:n_pann]})
    ax = axs[0]
    if asi is not None:
        t, n, s, a = asi
        ax.plot(t, n, color=BLU, lw=1.2, label="North")
        ax.plot(t, s, color=ROSSO, lw=1.2, label="South")
        ax.set_ylabel("Spot area, 13-month\nsmoothed (µhem)")
        ax.legend(loc="upper left", fontsize="small")
        _bande_cicli(ax, d, t0, t1, numeri=False)
        axs[1].fill_between(t, 0, a, where=a > 0, color=BLU, alpha=0.6, lw=0, interpolate=True)
        axs[1].fill_between(t, 0, a, where=a < 0, color=ROSSO, alpha=0.6, lw=0, interpolate=True)
        axs[1].axhline(0, color=GRIGIO, lw=0.5)
        axs[1].set_ylim(-1, 1)
        axs[1].set_ylabel("(N − S)/(N + S)")
    ax.set_title("North–South asymmetry of sunspot activity" + (" and solar polar fields" if n_pann == 3 else ""),
                 fontsize="medium")
    if n_pann == 3:
        p = d.polare
        ax3 = axs[2]
        ax3.plot(p[:, 0], p[:, 4], color=BLU, lw=1.1, label="North (filtered)")
        ax3.plot(p[:, 0], p[:, 5], color=ROSSO, lw=1.1, label="South (filtered)")
        ax3.plot(p[:, 0], p[:, 6], color="black", lw=0.9, ls="--", label="Average (N − S)/2")
        ax3.axhline(0, color=GRIGIO, lw=0.5)
        ax3.set_ylabel("Polar field (µT)")
        ax3.legend(loc="upper left", fontsize="x-small", ncol=3)
        _bande_cicli(ax3, d, max(t0, 1976), t1, numeri=False)
    for a_ in axs:
        a_.grid(alpha=0.25)
    axs[-1].set_xlim(t0, t1)
    axs[-1].set_xlabel("Year")
    _nota(fig, "Data: RGO/USAF/NOAA areas (D. Hathaway); Wilcox Solar Observatory polar field (Stanford).")


def disegna_confronto(fig, d, previsioni=True):
    cf = d.confronto()
    att = d.ciclo_attuale()
    ax = fig.add_subplot(111)
    mesi = cf["mesi"]
    for i in cf["completi"]:
        x, y = d.curva_ciclo(d.cicli[i])
        ax.plot(x, y, color="#d1d5db", lw=0.7, zorder=1)
    ax.fill_between(mesi, cf["media"] - cf["sd"], cf["media"] + cf["sd"], color="#9ca3af", alpha=0.25, lw=0,
                    label="Mean ± 1σ of cycles 1–24", zorder=2)
    ax.plot(mesi, cf["media"], color="black", lw=1.4, ls="--", label="Mean of cycles 1–24", zorder=3)
    colori = ("#2563eb", "#059669", "#7c3aed")
    for (rms, n, i), col in zip(cf["simili"], colori):
        x, y = d.curva_ciclo(d.cicli[i])
        ax.plot(x, y, color=col, lw=1.3, label=f"Cycle {n} (RMS difference {rms:.0f})", zorder=4)
    x, y = d.curva_ciclo(att)
    ax.plot(x, y, color=ROSSO, lw=2.6, label=f"Cycle {att['n']} (smoothed)", zorder=6)
    xm = (d.mese_t - att["min_t"]) * 12
    sel = xm >= 0
    ax.plot(xm[sel], d.mese_sn[sel], color=ROSSO, lw=0.6, alpha=0.5, zorder=5, label=f"Cycle {att['n']} (monthly)")
    if previsioni and d.noaa_prev is not None and len(d.noaa_prev):
        p = d.noaa_prev
        xp = (p[:, 0] - att["min_t"]) * 12
        ax.fill_between(xp, p[:, 2], p[:, 3], color=BLU, alpha=0.15, lw=0)
        ax.plot(xp, p[:, 1], color=BLU, lw=1.4, ls=":", label="NOAA SWPC prediction")
    ax.set_xlim(0, 168)
    ax.set_ylim(bottom=0)
    ax.set_xticks(np.arange(0, 169, 12))
    ax.set_xticklabels([str(k // 12) for k in np.arange(0, 169, 12)])
    ax.set_xlabel(f"Years since cycle minimum (cycle {att['n']}: {mese_anno(att['min_t'], 'en')})")
    ax.set_ylabel("13-month smoothed sunspot number")
    ax.set_title(f"Cycle {att['n']} compared with all previous cycles", fontsize="medium")
    ax.grid(alpha=0.25)
    ax.legend(loc="upper right", fontsize="small", framealpha=0.9)
    _nota(fig, "Grey: each complete cycle. Most similar = smallest RMS difference over the months of "
             f"cycle {att['n']} observed so far.")


def disegna_cicli(fig, d):
    """Regola di Waldmeier (salita contro altezza) e altezza/durata di ogni ciclo."""
    cc = [c for c in d.cicli if c.get("max_t")]
    att = d.ciclo_attuale()
    ax1, ax2 = fig.subplots(1, 2, gridspec_kw={"width_ratios": (1, 1.25)})
    comp = [c for c in cc if c["completo"]]
    x = np.array([c["salita"] for c in comp])
    y = np.array([c["max_sn"] for c in comp])
    ax1.scatter(x, y, color="#4b5563", s=22, zorder=3)
    for c in comp:
        ax1.annotate(str(c["n"]), (c["salita"], c["max_sn"]), xytext=(3, 2), textcoords="offset points", fontsize="x-small")
    if len(x) > 3:
        k, q = np.polyfit(x, y, 1)
        r = np.corrcoef(x, y)[0, 1]
        xx = np.linspace(x.min() - 0.3, x.max() + 0.3, 10)
        ax1.plot(xx, k * xx + q, color=GRIGIO, ls="--", lw=1, label=f"Linear fit, r = {r:.2f}")
    if att.get("max_t"):
        ax1.scatter([att["salita"]], [att["max_sn"]], color=ROSSO, s=60, marker="*", zorder=4,
                    label=f"Cycle {att['n']}")
    ax1.set_xlabel("Rise time, minimum → maximum (years)")
    ax1.set_ylabel("Maximum (13-month smoothed)")
    ax1.set_title("Waldmeier effect: strong cycles rise faster", fontsize="medium")
    ax1.legend(fontsize="small")
    ax1.grid(alpha=0.25)
    n = [c["n"] for c in cc]
    ax2.bar(n, [c["max_sn"] for c in cc], color=[ROSSO if c is att else "#fbbf24" for c in cc], edgecolor="none")
    for c in cc:
        if c.get("durata"):
            ax2.text(c["n"], c["max_sn"] + 4, f"{c['durata']:.1f}", ha="center", va="bottom", fontsize="xx-small",
                     rotation=90, color="#374151")
    ax2.set_xlabel("Cycle")
    ax2.set_ylabel("Maximum (13-month smoothed)")
    ax2.set_title("Height of each cycle (labels: length in years)", fontsize="medium")
    ax2.set_xticks(n)
    ax2.tick_params(axis="x", labelsize="x-small")
    ax2.set_ylim(0, max(c["max_sn"] for c in cc) * 1.18)
    ax2.grid(alpha=0.25, axis="y")
    _nota(fig, "Minima and maxima: WDC-SILSO table (13-month smoothed, V2.0)"
             + ("; current cycle maximum computed by this program." if att.get("max_calcolato") else "."))


# =========================================================================== salvataggi
def cartella_risultati():
    p = RISULTATI / time.strftime("%Y-%m-%d_%H%M")
    p.mkdir(parents=True, exist_ok=True)
    return p


def tabella_cicli_csv(d, percorso):
    with open(percorso, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["cycle", "minimum_date", "minimum_SN", "maximum_date", "maximum_SN", "rise_time_years",
                     "length_years", "maximum_source"])
        for c in d.cicli:
            w.writerow([c["n"], mese_anno(c["min_t"], "en"), f"{c['min_sn']:.1f}",
                        mese_anno(c["max_t"], "en") if c.get("max_t") else "",
                        f"{c['max_sn']:.1f}" if c.get("max_t") else "",
                        f"{c['salita']:.2f}" if c.get("salita") is not None else "",
                        f"{c['durata']:.2f}" if c.get("durata") is not None else "",
                        "this program" if c.get("max_calcolato") else "SILSO"])
    return percorso


def salva_scheda(d, cartella=None, avvisa=print):
    """Scheda PDF (più pagine, in inglese) + un PNG per grafico + tabella CSV dei cicli."""
    import matplotlib
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_pdf import PdfPages
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    cartella = Path(cartella or cartella_risultati())
    cartella.mkdir(parents=True, exist_ok=True)
    oggi = dt.date.today().isoformat()
    pdf = cartella / f"solar_cycle_report_{oggi}.pdf"
    pagine = [("sunspot_number_since_1700", lambda fig: disegna_numero(fig, d, "Dal 1700")),
              ("sunspot_number_last_5_cycles", lambda fig: disegna_numero(fig, d, "Ultimi 5 cicli")),
              ("butterfly_diagram", lambda fig: disegna_farfalla(fig, d)),
              ("north_south_polar_field", lambda fig: disegna_emisferi(fig, d)),
              ("cycle_comparison", lambda fig: disegna_confronto(fig, d)),
              ("cycle_heights_waldmeier", lambda fig: disegna_cicli(fig, d))]
    file = [pdf]
    stile = {"font.size": 10, "axes.titlesize": 12, "figure.dpi": 100}
    with matplotlib.rc_context(stile), PdfPages(pdf) as pp:
        fig = Figure(figsize=(11.69, 8.27))
        FigureCanvasAgg(fig)
        _pagina_titolo(fig, d)
        pp.savefig(fig)
        for nome, funzione in pagine:
            fig = Figure(figsize=(11.69, 8.27), layout="constrained")
            FigureCanvasAgg(fig)
            funzione(fig)
            _firma(fig)
            pp.savefig(fig)
            png = cartella / f"{nome}_{oggi}.png"
            fig.savefig(png, dpi=150)
            file.append(png)
            avvisa(f"salvato {png.name}")
        info = pp.infodict()
        info["Title"] = "The solar cycle – report"
        info["Author"] = "Edoardo Battistel"
    file.append(tabella_cicli_csv(d, cartella / f"solar_cycles_{oggi}.csv"))
    return file


def _pagina_titolo(fig, d):
    fig.text(0.07, 0.90, "The solar cycle", fontsize=26, fontweight="bold", color="#92400e")
    fig.text(0.07, 0.855, f"Report of {dt.date.today().strftime('%d %B %Y')} – Il ciclo del Sole {VERSIONE}",
             fontsize=12, color=GRIGIO)
    y = 0.78
    for r in d.riassunto("en"):
        fig.text(0.07, y, "• " + r, fontsize=12, wrap=True)
        y -= 0.045
    y -= 0.02
    fig.text(0.07, y, "Cycles (13-month smoothed sunspot number, SILSO V2.0)", fontsize=12, fontweight="bold")
    y -= 0.035
    righe = [f"{'Cycle':>5} {'Minimum':>10} {'SN':>6} {'Maximum':>10} {'SN':>6} {'Rise':>5} {'Length':>6}"]
    for c in d.cicli:
        righe.append(f"{c['n']:>5} {mese_anno(c['min_t'], 'en'):>10} {c['min_sn']:>6.1f} "
                     f"{(mese_anno(c['max_t'], 'en') if c.get('max_t') else ''):>10} "
                     f"{(c['max_sn'] if c.get('max_t') else float('nan')):>6.1f} "
                     f"{(c['salita'] if c.get('salita') is not None else float('nan')):>5.1f} "
                     f"{(c['durata'] if c.get('durata') is not None else float('nan')):>6.1f}")
    meta = (len(righe) + 1) // 2
    for k, colonna in enumerate((righe[:meta], [righe[0]] + righe[meta:])):
        fig.text(0.07 + 0.45 * k, y, "\n".join(colonna).replace("nan", "   "), fontsize=8.5, family="monospace", va="top")
    fig.text(0.07, 0.05, "Sources: WDC-SILSO, Royal Observatory of Belgium, Brussels (CC BY-NC 4.0); Royal Greenwich "
             "Observatory / USAF / NOAA sunspot groups (D. Hathaway, solarcyclescience.com);\nNOAA Space Weather "
             "Prediction Center; Wilcox Solar Observatory (Stanford).", fontsize=8, color=GRIGIO)
    _firma(fig)


# =========================================================================== autotest del motore
ESEMPIO_SILSO_M = "1749;01;1749.042;  96.7; -1.0;   -1;1\n2026;11;2026.873;  67.0; 12.6;  808;0\n"
ESEMPIO_CICLI = ("<pre>01    1755 02   14.0  1761 06   144.1   11  04\n"
                 "24    2008 12    2.2  2014 04   116.4 11 00\n25    2019 12    1.8</pre>")
ESEMPIO_G = ("1874 5 9.500    31   00  0  0  0  0  0   0  0.  0.0   0.0 -10.0  -9.3   0.0\n"
             "2026 1 1.000   14317 B    Cao   72    5  160 0.974 282.1  15.0  11.0  76.0\n")
ESEMPIO_POLARE = ("1976:05:31_21h:07m:13s    89N -126S  108Avg   20nhz filt:  111Nf  -92Sf  101Avgf\n"
                  "2026:06:18_21h:07m:13s   XXXN  XXXS  XXXAvg   20nhz filt:  XXXNf  XXXSf  XXXAvgf\n")


def autotest_motore(d=None, stampa=print):
    """Prove dei lettori su righe d'esempio e, con i dati veri, controlli di buon senso."""
    prove = []

    def prova(nome, ok, nota=""):
        prove.append(ok)
        stampa(f"  {'OK  ' if ok else 'NO  '} {nome}" + (f" – {nota}" if nota else ""))
    a = leggi_silso(ESEMPIO_SILSO_M)
    prova("lettura SILSO", a.shape == (2, 7) and a[1, 3] == 67.0)
    c = leggi_tabella_cicli(ESEMPIO_CICLI)
    prova("tabella dei cicli", len(c) == 1 and c[0]["max_sn"] == 144.1, f"{len(c)} righe (solo la prima è consecutiva)")
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        Path(tmp, "g2026.txt").write_text(ESEMPIO_G[ESEMPIO_G.index("2026"):])
        Path(tmp, "g1874.txt").write_text(ESEMPIO_G[:ESEMPIO_G.index("2026")])
        g = leggi_gruppi(tmp)
    prova("gruppi di macchie (colonne 41–44 area, 64–68 latitudine)",
          len(g["lat"]) == 1 and g["lat"][0] == 11.0 and abs(g["area"][0] - 160 * 1.4) < 1e-9,
          "riga 1874 di soli zeri = giorno osservato senza macchie")
    p = leggi_polare(ESEMPIO_POLARE)
    prova("campo dei poli Wilcox", p.shape == (1, 7) and p[0, 4] == 111 and p[0, 5] == -92)
    t = anno_decimale(2024, 10)
    prova("date", abs(t - 2024.792) < 0.001 and mese_anno(t) == "ott 2024")
    if d is not None:
        prova("SILSO annuale dal 1700", d.anno_t[0] == 1700.5 and len(d.anno_t) > 320, f"{len(d.anno_t)} anni")
        prova("SILSO mensile fino a ieri", d.ultimo_mese()[0] > dt.date.today().year - 1, mese_anno(d.ultimo_mese()[0]))
        prova("almeno 25 cicli", len(d.cicli) >= 25, f"{len(d.cicli)}")
        # minimi della tabella SILSO ritrovati dal programma (controllo dei calcoli)
        # (minimi «piatti»: nel 1996 maggio e agosto valgono entrambi 11,2 e SILSO sceglie agosto;
        #  si controlla che il mese della tabella sia un minimo vero, entro 0,5, nei 2 anni attorno)
        mine = trova_minimi(d.lisc_t, np.nan_to_num(d.lisc_sn, nan=-1))
        scarti, mesi = [], []
        for c in d.cicli:
            if c["n"] < 2:
                continue
            i = int(np.argmin(np.abs(d.lisc_t - c["min_t"])))
            finestra = d.lisc_sn[max(0, i - 24): i + 25]
            scarti.append(d.lisc_sn[i] - np.nanmin(finestra))
            vic = min(mine, key=lambda m: abs(m[0] - c["min_t"]))
            mesi.append(abs(vic[0] - c["min_t"]) * 12)
        prova("minimi della tabella SILSO confermati dai dati lisciati", max(scarti) <= 0.5 and max(mesi) <= 6,
              f"scarto massimo {max(scarti):.1f}, mese diverso al massimo di {max(mesi):.0f} (minimi piatti) "
              f"su {len(scarti)} cicli")
        att = d.ciclo_attuale()
        prova("massimo del ciclo in corso", att.get("max_sn", 0) > 50, f"ciclo {att['n']}: {att.get('max_sn')} "
              f"a {mese_anno(att['max_t']) if att.get('max_t') else '?'}")
        if d.farfalla is not None and len(d.gruppi["anni"]) > 100:
            gr = d.gruppi
            ta = ordinale_in_anno(gr["giorno"])
            buone, prove_s, righe = 0, 0, []
            for c in d.cicli:
                if not c["completo"] or c["min_t"] < 1878:
                    continue
                pr = (ta >= c["min_t"] + 0.5) & (ta < c["min_t"] + 2.5)
                ul = (ta >= c["fine_t"] - 2.5) & (ta < c["fine_t"] - 0.3)
                if pr.sum() >= 20 and ul.sum() >= 20:
                    prove_s += 1
                    lp = np.average(np.abs(gr["lat"][pr]), weights=gr["area"][pr])
                    lu = np.average(np.abs(gr["lat"][ul]), weights=gr["area"][ul])
                    buone += lp > lu + 5
                    righe.append(f"{c['n']}: {lp:.1f}° → {lu:.1f}°")
                else:
                    righe.append(f"{c['n']}: pochi dati ({pr.sum()} e {ul.sum()} gruppi-giorno)")
            stampa("       latitudine media all'inizio → alla fine del ciclo: " + "; ".join(righe))
            prova("legge di Spörer in ogni ciclo dal 12 (inizio più alto di 5° rispetto alla fine)",
                  prove_s >= 12 and buone == prove_s, f"{buone}/{prove_s} cicli")
            lat = np.abs(gr["lat"])
            prova("macchie quasi tutte entro 40° di latitudine", np.mean(lat < 40) > 0.995, f"{100 * np.mean(lat < 40):.2f} %")
        cf = d.confronto()
        prova("cicli simili al ciclo in corso", len(cf["simili"]) == 3,
              ", ".join(f"{n} ({r:.0f})" for r, n, i in cf["simili"]))
    return sum(prove), len(prove)


if __name__ == "__main__":
    # prova veloce senza finestra: python3 motore_ciclo.py [cartella_cache]
    import matplotlib
    matplotlib.use("Agg")
    cache = sys.argv[1] if len(sys.argv) > 1 else None
    if cache is None:
        print(aggiorna_dati())
    d = Dati(cache)
    print("\n".join(d.riassunto("it")))
    print(autotest_motore(d))
    print(salva_scheda(d, Path(cache or CACHE).parent / "prova_scheda"))
