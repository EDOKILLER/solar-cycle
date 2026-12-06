<p align="center"><img src="ciclo_sole.png" width="128" alt="The Solar Cycle icon"></p>

# The Solar Cycle

*Sunspots since 1700, the butterfly diagram of 150 years of sunspot groups, and cycle 25 compared with every cycle before it* — original Italian name: «Il ciclo del Sole»

The Sun goes through a cycle of about eleven years: sunspots grow in number and then fade away, and during each cycle
they are born closer and closer to the equator. This desktop program downloads the official data every time it starts
and rebuilds the classic plots of solar physics: the international sunspot number since 1700 with the cycles numbered,
the **butterfly diagram** of every sunspot group observed since 1874, the north–south asymmetry and the magnetic field
of the Sun's poles, and a comparison of the current cycle 25 with all the cycles since 1755.

## Features

* **Sunspot number** (SILSO V2.0): yearly since 1700, monthly and 13-month smoothed since 1749, cycles numbered;
  NOAA SWPC prediction with its uncertainty band, the SILSO 12–18-month forecast and the 2019 panel prediction for cycle 25
* **Butterfly diagram** of all sunspot groups since 1874 (Royal Greenwich Observatory until 1976, then USAF/NOAA with the
  areas multiplied by 1.4 as in Hathaway's database): one column per solar rotation (27.3 days), one row per degree of
  latitude, colour = spot area; mean latitude of the spots in each hemisphere (Spörer's law); today's NOAA active regions
  marked on the plot; total spot area below
* **North and South**: spot area of each hemisphere, asymmetry (N − S)/(N + S), and the polar magnetic fields measured by
  the Wilcox Solar Observatory since 1976
* **Comparison**: cycle 25 against the mean ± 1σ of all complete cycles and the three most similar cycles
* **Cycles**: table of minima, maxima, rise times and lengths of every cycle, and the Waldmeier effect (strong cycles rise faster)
* Plot period: since 1700, since 1874, last 5 cycles or last 2 cycles; predictions, Spörer line and today's regions can be switched on and off
* Report in English: a 7-page PDF (summary page with the cycle table + 6 plots), one PNG per plot and a CSV of the cycles
* Local cache: daily refresh of SILSO and NOAA, the sunspot-group archive downloaded once (5.6 MB); works offline with the last copies
* Only numpy, matplotlib and Pillow (no astropy, no scipy); every network request has a time-out and uses IPv4 only

## Tested on real data

* Cycle 25: minimum December 2019 (smoothed SN 1.8, SILSO); smoothed maximum **160.9 in October 2024**, 4.8 years after
  the minimum (computed by the program; not yet in the official SILSO table). Most similar earlier cycles: 15, 16 and 12.
* The minima of the SILSO cycle table are confirmed by the smoothed series for all 24 cycles (where several months share
  the same smoothed value, SILSO may pick a different one of them).
* **Spörer's law in every cycle** from 12 to 24 (255,677 sunspot-group days): the area-weighted mean latitude goes from
  18–24° in the first years of each cycle to 8–10° at its end (e.g. cycle 19: 23.0° → 10.2°; cycle 24: 19.8° → 9.5°);
  99.8 % of the groups lie within 40° of the equator.
* Waldmeier effect on cycles 1–24: correlation between rise time and maximum r = −0.75.
* Wilcox polar fields (filtered, January 2026): North −32 µT, South +16 µT — the polarity reversal of cycle 25 is complete.

> **Language note.** The interface is in **Italian** (large, adjustable text, 100–200 %); plots, the PDF/PNG report and the
> CSV are in **English**. Code comments are in Italian. The original Italian guide is [`LEGGIMI.txt`](LEGGIMI.txt).

**Version:** 1.0 (2026-12-06). **Status:** Stable: 1.0 built and installed on Ubuntu, self-test 9/9 passed (window checked at 100/150/200 %, 0 problems).

## Quick start

Requirements: Python 3.10+ (tested with Python 3.14 on Ubuntu) with `tkinter` (Ubuntu: `sudo apt install python3-tk`).

```bash
git clone https://github.com/EDOKILLER/solar-cycle.git
cd solar-cycle
python3 -m pip install -r requirements.txt

python3 ciclo_sole.py --autotest      # readers, real-data checks (minima, Spörer's law…), plots, report, window
python3 ciclo_sole.py --scheda        # PDF + PNG + CSV report from the terminal, no window
python3 ciclo_sole.py                 # opens the window
```

Data and reports are kept in `~/Scrivania/Astronomia/Ciclo_sole/` (`cache/` and `Risultati/<date_time>/`); change
`BASE` at the top of `motore_ciclo.py` to use another folder. `--senza-rete` uses only the data already downloaded.

### Standalone executable

`bash crea_eseguibile_ubuntu.sh` runs the self-test, builds a single-file executable with PyInstaller, runs the self-test
again on the executable and adds the program with its icon to the application menu and the desktop (first time on
GNOME: right-click → *Allow launching*). The build script was written for the author's machine (it uses a virtual
environment in `~/Claude/Astropy/venv_compila`): check the paths at the top before running it.

The window is built with `finestra_comune.py`, a small shared Tk library used by the author's programs (scalable text,
large controls, a common window self-test).

## Data sources and acknowledgements

Data are downloaded at run time from public services; none are included in this repository. If you publish results,
please follow their acknowledgement policies:

* [WDC-SILSO, Royal Observatory of Belgium, Brussels](https://www.sidc.be/SILSO/) — international sunspot number V2.0,
  hemispheric numbers, cycle table and forecasts (CC BY-NC 4.0; cite "Source: WDC-SILSO, Royal Observatory of Belgium, Brussels"
  and Clette et al. 2014, Space Sci. Rev. 186, 35)
* [Royal Greenwich Observatory / USAF / NOAA sunspot-group database](https://solarcyclescience.com/activeregions.html),
  maintained by D. Hathaway (Hathaway 2015, Living Rev. Sol. Phys. 12, 4)
* [NOAA Space Weather Prediction Center](https://www.swpc.noaa.gov/) — observed solar-cycle indices, cycle predictions, daily active regions
* [Wilcox Solar Observatory](http://wso.stanford.edu/) — polar field observations (J. T. Hoeksema, Stanford; Svalgaard, Duvall & Scherrer 1978)

Note: the program first downloads the sunspot-group archive as a ZIP file; the archive also contains macOS metadata files
(`__MACOSX/._gYYYY.txt`) that are skipped, and every cached year file is checked before use.

This project is independent and not endorsed by any of these institutions.

## License

Code: [BSD 3-Clause](LICENSE) © 2026 Edoardo Battistel. You can use, modify and redistribute it, also commercially, as
long as you keep the copyright notice; the author's name may not be used to promote derived works without permission.
The SILSO data downloaded by the program are licensed separately (CC BY-NC 4.0). If you use this software in research,
see [`CITATION.cff`](CITATION.cff).

---
Part of a series of astronomy programs by Edoardo Battistel — see also
[The Sun Day by Day](https://github.com/EDOKILLER/the-sun-day-by-day) and the other repositories on
[this profile](https://github.com/EDOKILLER?tab=repositories).
