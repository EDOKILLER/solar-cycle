#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Il ciclo del Sole 1.0 – macchie solari dal 1700, diagramma a farfalla, Nord e Sud, ciclo 25
© 2026 Edoardo Battistel · licenza BSD-3

Finestra costruita con la libreria comune finestra_comune.py 1.1.
Uso:
    python3 ciclo_sole.py                     finestra
    python3 ciclo_sole.py --autotest          prove dei calcoli + dati veri + finestra (controlla_finestra)
    python3 ciclo_sole.py --scala 200         dimensione del testo all'avvio
    python3 ciclo_sole.py --scheda            scheda PDF + PNG + CSV senza finestra
    python3 ciclo_sole.py --senza-rete        usa solo i dati già scaricati
"""
import argparse
import sys
import tempfile
import time
import traceback
from pathlib import Path

import motore_ciclo as mc

VERSIONE = mc.VERSIONE
NOME = "Il ciclo del Sole"
SPUNTE = (("previsioni", "Previsioni NOAA e SILSO"),
          ("spoerer", "Latitudine media delle macchie (legge di Spörer)"),
          ("oggi", "Regioni attive di oggi sulla farfalla"))
BASE = dict(periodo="Dal 1700", previsioni=True, spoerer=True, oggi=True)


class Programma:
    def __init__(self, autotest=False, scala=None, rete=True):
        import finestra_comune as fc
        from tkinter import ttk
        import tkinter as tk
        self.fc, self.tk, self.ttk = fc, tk, ttk
        self.autotest = autotest
        self.rete = rete
        f = self.f = fc.Finestra("CicloSole", f"{NOME} {VERSIONE} – le macchie solari dal 1700 a oggi",
                                 programma="ciclo_sole", icona="ciclo_sole.png", versione=VERSIONE,
                                 impostazioni_base=BASE, autotest=autotest, scala=scala)
        self.imp = f.impostazioni
        # riga di stato sempre corta (regola 22a): anche «Grafico salvato: <percorso>» della libreria
        f.stato = lambda testo, _orig=fc.Finestra.stato: _orig(f, self.breve(testo))
        self.dati = None
        self.cartella = None
        self.lavoro_dati = None
        self.lavoro_scheda = None
        self.errori = []
        self.note = []
        self._costruisci()
        f.radice.after(200, self.carica)

    # ------------------------------------------------------------------ finestra
    def _costruisci(self):
        fc, ttk, tk, f = self.fc, self.ttk, self.tk, self.f
        pannello = fc.PannelloDiviso(f.corpo)
        pannello.pack(fill="both", expand=True)
        col = self.colonna = fc.ColonnaScorrevole(pannello)
        destra = ttk.Frame(pannello)
        pannello.metti(col, destra)
        i = col.interno
        intro = fc.Etichetta(i, "Il Sole ha un ciclo di circa 11 anni: le macchie crescono e calano, e durante il ciclo "
                                "nascono sempre più vicino all'equatore. Qui ci sono tutti i cicli dal 1755 a oggi.",
                             style="Piccolo.TLabel")
        col.aggiungi(intro)
        f.nascondi_da_scala(intro)
        col.aggiungi(fc.Etichetta(i, "Il ciclo di adesso", style="Titolo.TLabel"), pady=(4, 2))
        self.info = col.aggiungi(fc.Etichetta(i, "Carico i dati…"))
        periodo = self.imp.get("periodo") if self.imp.get("periodo") in mc.PERIODI else BASE["periodo"]
        self.t_periodo = col.aggiungi(fc.RigaTendina(i, "Periodo dei grafici", list(mc.PERIODI),
                                                     tk.StringVar(f.radice, value=periodo), larga=True,
                                                     comando=self._cambio_periodo))
        cornice = ttk.LabelFrame(i, text="Cosa mostrare", padding=(8, 4, 8, 4))
        cornice.columnconfigure(0, weight=1)
        self.spunte = {}
        for r, (k, testo) in enumerate(SPUNTE):
            s = fc.Spunta(cornice, testo, tk.BooleanVar(f.radice, value=bool(self.imp.get(k, BASE[k]))),
                          comando=lambda k=k: self._cambio_spunta(k))
            s.grid(row=r, column=0, sticky="ew", pady=(0, 2))
            self.spunte[k] = s
        self.p_opzioni = fc.PulsanteOpzioni(i, cornice)
        col.aggiungi(self.p_opzioni, sticky="w")
        col.aggiungi(cornice)
        self.suggerimento = col.aggiungi(fc.Suggerimento(i))
        riga = fc.RigaPulsanti(i)
        self.b_aggiorna = riga.pulsante("Aggiorna i dati", lambda: self.carica(forza=True), grande=True)
        col.aggiungi(riga)
        col.aggiungi(f.tendina_scala(i))
        # schede (nomi corti, regola 19)
        sc = self.schede = fc.Schede(destra)
        sc.pack(fill="both", expand=True)
        self.g_numero = fc.Grafico(sc.aggiungi("Numero"), nome_file="sunspot_number")
        self.g_numero.pack(fill="both", expand=True)
        self.g_farfalla = fc.Grafico(sc.aggiungi("Farfalla"), nome_file="butterfly_diagram")
        self.g_farfalla.pack(fill="both", expand=True)
        self.g_emisferi = fc.Grafico(sc.aggiungi("Nord e Sud"), nome_file="north_south_polar_field")
        self.g_emisferi.pack(fill="both", expand=True)
        self.g_confronto = fc.Grafico(sc.aggiungi("Confronto"), nome_file="cycle_comparison")
        self.g_confronto.pack(fill="both", expand=True)
        cic = sc.aggiungi("Cicli", padding=8)
        cic.columnconfigure(0, weight=1)
        cic.rowconfigure(1, weight=2)
        cic.rowconfigure(2, weight=3)
        self.testo_cicli = fc.Etichetta(cic, "Minimi e massimi del numero lisciato su 13 mesi (tabella SILSO).")
        self.testo_cicli.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        self.tab_cicli = fc.Tabella(cic, [("n", "Ciclo", "25"), ("min", "Minimo", "dic 2019"), ("smin", "SN min.", "999,9"),
                                          ("max", "Massimo", "ott 2024"), ("smax", "SN max.", "999,9"),
                                          ("sal", "Salita", "99,9 anni"), ("dur", "Durata", "99,9 anni")], altezza=6)
        self.tab_cicli.grid(row=1, column=0, sticky="nsew")
        self._non_allargare(self.tab_cicli)
        # senza la fila di pulsanti: al 200 % non ci sta in altezza (regola 22d); il grafico è anche nel PDF
        self.g_cicli = fc.Grafico(cic, nome_file="cycle_heights_waldmeier", pulsanti=False)
        self.g_cicli.grid(row=2, column=0, sticky="nsew", pady=(6, 0))
        note = fc.ColonnaScorrevole(sc.aggiungi("Note"), caratteri=0)
        note.pack(fill="both", expand=True)
        for titolo, testo in mc.NOTE_IT:
            note.aggiungi(fc.Etichetta(note.interno, titolo, style="Titolo.TLabel"), pady=(8, 2))
            note.aggiungi(fc.Etichetta(note.interno, testo), pady=(0, 6))
        self.registro = fc.Registro(sc.aggiungi("Registro"))
        self.registro.pack(fill="both", expand=True)
        # barra in basso
        b = f.barra
        self.b_scheda = b.pulsante("Salva la scheda (PDF + PNG)", self.salva_scheda, grande=True)
        b.pulsante("Apri la cartella dei risultati", self.apri_cartella)
        b.pulsante("Esci", f.chiudi)

    @staticmethod
    def _non_allargare(tabella):
        """Regola 22c: la tabella prende lo spazio della griglia e non allarga la finestra."""
        tabella.configure(width=200, height=120)
        tabella.grid_propagate(False)

    # ------------------------------------------------------------------ messaggi
    def avvisa(self, testo):
        self.registro.scrivi(f"{time.strftime('%H:%M:%S')}  {testo}")
        self.f.stato(self.breve(testo))
        if self.autotest:
            print("   ·", testo, flush=True)

    @staticmethod
    def breve(testo, massimo=90):
        """Riga di stato corta: una riga, percorsi ridotti al nome del file (regola 22a)."""
        riga = str(testo).splitlines()[0] if str(testo).strip() else ""
        riga = " ".join(Path(p).name if "/" in p and len(p) > 25 else p for p in riga.split(" "))
        return riga if len(riga) <= massimo else riga[:massimo - 1] + "…"

    def _errore(self, titolo, testo):
        self.errori.append(f"{titolo}: {testo[-500:]}")
        self.registro.scrivi(testo)
        self.f.errore(titolo, testo[-3000:])

    # ------------------------------------------------------------------ dati
    def carica(self, forza=False):
        if self.lavoro_dati is not None and self.lavoro_dati.attivo:
            return
        rete = self.rete

        def lavoro(avvisa, fermo):
            avvisa("controllo i dati (SILSO, Greenwich/NOAA, NOAA SWPC, Wilcox)…" if rete else "uso i dati già scaricati…")
            note, errori = mc.aggiorna_dati(avvisa, rete, forza)
            if errori:
                raise RuntimeError("Dati essenziali mancanti:\n" + "\n".join(errori))
            return note, mc.Dati(avvisa=avvisa)
        self.lavoro_dati = self.fc.Lavoro(self.f, lavoro, al_termine=self._caricato,
                                          al_errore=lambda t: self._errore("Dati non caricati", t),
                                          al_messaggio=self.avvisa, pulsanti=[self.b_aggiorna, self.b_scheda])

    def _caricato(self, valore):
        note, d = valore
        self.dati = d
        self.note = list(note) + list(d.note)
        for n in self.note:
            self.registro.scrivi("nota: " + n)
        self.info.configure(text="\n".join(d.riassunto("it")))
        self.suggerimento.mostra(f"{len(self.note)} avvisi sui dati: vedi la scheda «Registro»." if self.note else "")
        self._riempi_cicli()
        self._disegna()
        c = d.ciclo_attuale()
        self.avvisa(f"pronto: {len(d.cicli)} cicli, {len(d.gruppi['lat'])} gruppi di macchie-giorno; ciclo {c['n']} in corso")

    def _riempi_cicli(self):
        d = self.dati
        self.tab_cicli.svuota()
        nf = lambda x: f"{x:.1f}".replace(".", ",")
        for c in d.cicli:
            self.tab_cicli.inserisci([c["n"], mc.mese_anno(c["min_t"]), nf(c["min_sn"]),
                                      mc.mese_anno(c["max_t"]) + (" *" if c.get("max_calcolato") else "") if c.get("max_t") else "–",
                                      nf(c["max_sn"]) if c.get("max_t") else "–",
                                      f"{nf(c['salita'])} anni" if c.get("salita") is not None else "–",
                                      f"{nf(c['durata'])} anni" if c.get("durata") is not None else "in corso"])
        comp = [c for c in d.cicli if c["completo"]]
        durata = sum(c["durata"] for c in comp) / len(comp)
        self.testo_cicli.configure(text=(
            f"{len(d.cicli)} cicli dal 1755. Durata media dei cicli completi: {nf(durata)} anni "
            f"(da {nf(min(c['durata'] for c in comp))} a {nf(max(c['durata'] for c in comp))}). "
            "* = massimo calcolato dal programma (non ancora nella tabella SILSO)."))

    def _disegna(self):
        d = self.dati
        if d is None:
            return
        periodo = self.t_periodo.get()
        prev, spo, oggi = (self.spunte[k].get() for k in ("previsioni", "spoerer", "oggi"))
        self.g_numero.disegna(lambda fig: mc.disegna_numero(fig, d, periodo, prev))
        p_farf = periodo if mc.PERIODI.get(periodo) != 1700.0 else "Dal 1874 (catalogo delle macchie)"
        self.g_farfalla.disegna(lambda fig: mc.disegna_farfalla(fig, d, p_farf, spo, oggi))
        self.g_emisferi.disegna(lambda fig: mc.disegna_emisferi(fig, d, p_farf))
        self.g_confronto.disegna(lambda fig: mc.disegna_confronto(fig, d, prev))
        self.g_cicli.disegna(lambda fig: mc.disegna_cicli(fig, d))

    def _cambio_periodo(self, valore):
        self.imp.imposta("periodo", valore)
        self._disegna()

    def _cambio_spunta(self, chiave):
        self.imp.imposta(chiave, self.spunte[chiave].get())
        self._disegna()

    # ------------------------------------------------------------------ salvataggi
    def salva_scheda(self):
        if self.dati is None:
            self.f.messaggio("Scheda", "Aspetta che i dati siano caricati.")
            return
        d = self.dati
        if self.cartella is None:
            self.cartella = mc.cartella_risultati()
        cartella = self.cartella

        def fine(file):
            self.avvisa("scheda salvata: " + ", ".join(Path(p).name for p in file))
            if not self.autotest:
                self.f.messaggio("Scheda salvata", "Ho salvato in " + str(cartella) + ":\n"
                                 + "\n".join(Path(p).name for p in file))
        self.lavoro_scheda = self.fc.Lavoro(self.f, lambda avvisa, fermo: mc.salva_scheda(d, cartella, avvisa),
                                            al_termine=fine, al_errore=lambda t: self._errore("Scheda non salvata", t),
                                            al_messaggio=self.avvisa, pulsanti=[self.b_scheda])

    def apri_cartella(self):
        p = self.cartella or mc.RISULTATI
        p.mkdir(parents=True, exist_ok=True)
        if not self.fc.apri_con_sistema(p):
            self.f.messaggio("Cartella dei risultati", str(p))

    def avvia(self):
        self.f.avvia()


# =========================================================================== senza finestra
def senza_finestra(args):
    note, errori = mc.aggiorna_dati(print, not args.senza_rete)
    for n in note:
        print("nota:", n)
    if errori:
        print("ERRORE – dati essenziali mancanti:\n" + "\n".join(errori))
        return 1
    d = mc.Dati()
    print("\n".join(d.riassunto("it")))
    cartella = Path(args.cartella) if args.cartella else mc.cartella_risultati()
    for p in mc.salva_scheda(d, cartella):
        print("salvato:", p)
    return 0


# =========================================================================== autotest
def autotest(scala=None, rete=True):
    print(f"=== AUTOTEST {NOME} {VERSIONE} – {time.strftime('%d/%m/%Y %H:%M:%S')}")
    import numpy as np
    import matplotlib
    print(f"Python {sys.version.split()[0]}, numpy {np.__version__}, matplotlib {matplotlib.__version__}")
    esiti = []
    print("--- 1. Lettori dei file (righe d'esempio)")
    ok, n = mc.autotest_motore()
    esiti.append(("lettori dei file", ok == n, f"{ok}/{n}"))
    mc.RISULTATI = Path(tempfile.mkdtemp(prefix="ciclo_sole_autotest_"))   # non tocca i risultati di Edoardo
    print("--- 2. Finestra e dati veri")
    p = Programma(autotest=True, scala=scala, rete=rete)
    import finestra_comune as fc
    r = p.f.radice
    r.deiconify()

    def attendi(condizione, secondi, nome):
        fine = time.time() + secondi
        while time.time() < fine:
            r.update()
            if condizione():
                return True
            time.sleep(0.03)
        print(f"  NO   tempo scaduto: {nome}")
        return False
    if not attendi(lambda: p.dati is not None or p.errori, 600, "caricamento dei dati") or p.dati is None:
        esiti.append(("dati", False, "; ".join(p.errori)[:400]))
    else:
        d = p.dati
        esiti.append(("dati caricati", True, f"{len(d.cicli)} cicli, {len(d.gruppi['anni'])} anni di gruppi, "
                                             f"{len(d.gruppi['lat'])} gruppi-giorno"))
        esiti.append(("gruppi di macchie completi (1874–oggi)", len(d.gruppi["anni"]) >= time.localtime().tm_year - 1874,
                      f"{len(d.gruppi['anni'])} anni"))
        print("--- 3. Calcoli sui dati veri")
        ok, n = mc.autotest_motore(d)
        esiti.append(("calcoli sui dati veri", ok == n, f"{ok}/{n}"))
        for avviso in p.note:
            print("  nota:", avviso)
        print("--- 4. Grafici in tutte le schede e con tutte le scelte")
        grafici = [(0, p.g_numero), (1, p.g_farfalla), (2, p.g_emisferi), (3, p.g_confronto), (4, p.g_cicli)]
        mancati = []
        for giro, periodo in enumerate(mc.PERIODI):
            p.t_periodo.set(periodo)
            p._cambio_periodo(periodo)
            for k in p.spunte:                       # un giro con le spunte spente, uno accese
                p.spunte[k].set(giro % 2 == 1)
                p._cambio_spunta(k)
            for indice, g in grafici:                # un grafico si disegna solo quando la sua scheda si vede
                p.schede.select(p.schede.tabs()[indice])
                attendi(lambda: g.disegnato_a is not None, 20, f"grafico {p.schede.tab(p.schede.tabs()[indice], 'text')}")
                if g.disegnato_a is None:
                    mancati.append(f"{p.schede.tab(p.schede.tabs()[indice], 'text')} ({periodo})")
        for k in p.spunte:
            p.spunte[k].set(True)
            p._cambio_spunta(k)
        esiti.append(("cinque grafici disegnati con i 4 periodi e le spunte", not mancati,
                      "20 disegni" if not mancati else "mancano: " + ", ".join(mancati)))
        p.t_periodo.set(BASE["periodo"])
        p._cambio_periodo(BASE["periodo"])
        esiti.append(("tabella dei cicli", len(p.tab_cicli.righe()) == len(d.cicli), f"{len(p.tab_cicli.righe())} righe"))
        print("--- 5. Scheda PDF + PNG + CSV")
        p.salva_scheda()
        attendi(lambda: p.lavoro_scheda is not None and not p.lavoro_scheda.attivo, 120, "scheda PDF")
        pdf = list(p.cartella.glob("*.pdf")) if p.cartella else []
        png = list(p.cartella.glob("*.png")) if p.cartella else []
        esiti.append(("scheda PDF + 6 PNG + CSV", bool(pdf) and pdf[0].stat().st_size > 100000 and len(png) == 6,
                      f"{pdf[0].name} {pdf[0].stat().st_size // 1024} kB, {len(png)} PNG" if pdf else "manca"))
        print("--- 6. Controllo della finestra (libreria comune)")
        p.schede.select(p.schede.tabs()[0])
        fc.aspetta(r, 0.5)
        controlli, problemi = fc.controlla_finestra(p.f)
        esiti.append(("finestra", not problemi, f"{controlli} controlli, {len(problemi)} problemi"))
    esiti.append(("nessun errore nella finestra", not p.errori, "; ".join(p.errori)[:300]))
    print("--- RIASSUNTO")
    for nome, ok, nota in esiti:
        print(f"  {'OK  ' if ok else 'NO  '} {nome}" + (f"  – {nota}" if nota else ""))
    tutti_ok = all(e[1] for e in esiti)
    print(f"{sum(e[1] for e in esiti)}/{len(esiti)} – " + ("AUTOTEST SUPERATO" if tutti_ok else "AUTOTEST NON SUPERATO"))
    try:
        p.f.chiudi()
    except Exception:
        pass
    return 0 if tutti_ok else 1


def main():
    ap = argparse.ArgumentParser(description=f"{NOME} {VERSIONE} – © 2026 Edoardo Battistel")
    ap.add_argument("--autotest", action="store_true")
    ap.add_argument("--scala", type=int, choices=(100, 125, 150, 175, 200))
    ap.add_argument("--scheda", action="store_true", help="scheda PDF + PNG + CSV senza finestra")
    ap.add_argument("--cartella", help="cartella per la scheda (con --scheda)")
    ap.add_argument("--senza-rete", action="store_true", help="usa solo i dati già scaricati")
    args = ap.parse_args()
    scala = args.scala / 100 if args.scala else None
    if args.autotest:
        try:
            return autotest(scala, rete=not args.senza_rete)
        except Exception:
            traceback.print_exc()
            print("AUTOTEST NON SUPERATO (eccezione)")
            return 1
    if args.scheda:
        import matplotlib
        matplotlib.use("Agg")
        return senza_finestra(args)
    Programma(scala=scala, rete=not args.senza_rete).avvia()
    return 0


if __name__ == "__main__":
    sys.exit(main())
