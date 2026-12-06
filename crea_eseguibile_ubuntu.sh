#!/usr/bin/env bash
# =============================================================================
# Il ciclo del Sole 1.0 – crea l'eseguibile per Ubuntu, lo prova e lo installa (menu + Scrivania)
# © 2026 Edoardo Battistel
#
# Uso:  cd ~/Claude/Astropy/programma_ciclo_sole/versione_1.0
#       bash crea_eseguibile_ubuntu.sh 2>&1 | tee ~/Claude/Astropy/ciclo_sole_compila.txt
# Usa il venv ~/Claude/Astropy/venv_compila (PyInstaller), che vede numpy, matplotlib e Pillow
# di sistema. Astropy e scipy non servono.
# =============================================================================
set -e
cd "$(dirname "$(readlink -f "$0")")"
PY="$HOME/Claude/Astropy/venv_compila/bin/python"

for f in ciclo_sole.py motore_ciclo.py finestra_comune.py ciclo_sole.png; do
    [ -f "$f" ] || { echo "ERRORE: manca $f in questa cartella ($(pwd))."; exit 1; }
done
[ -x "$PY" ] || { echo "ERRORE: non trovo $PY"; exit 1; }
grep -q 'VERSIONE_FINESTRA = "1.1"' finestra_comune.py || { echo "ERRORE: finestra_comune.py non è la 1.1"; exit 1; }

echo "=== 1/4  Autotest dallo script (apre la finestra; la prima volta scarica i dati, 1–3 minuti) ==="
if ! "$PY" ciclo_sole.py --autotest; then
    echo "L'autotest dello script è FALLITO: mandami il testo qui sopra."
    exit 1
fi

META=""
for m in numpy pillow matplotlib packaging; do
    if "$PY" -c "import importlib.metadata as im, sys; im.version(sys.argv[1])" "$m" 2>/dev/null; then
        META="$META --copy-metadata $m"
    fi
done

echo "=== 2/4  Creazione dell'eseguibile (qualche minuto) ==="
"$PY" -m PyInstaller --noconfirm --clean --onefile --windowed \
    --name CicloSole \
    --add-data "ciclo_sole.png:." \
    $META \
    --hidden-import motore_ciclo \
    --hidden-import finestra_comune \
    --hidden-import matplotlib.backends.backend_tkagg \
    --hidden-import matplotlib.backends.backend_pdf \
    --hidden-import matplotlib.backends.backend_agg \
    --hidden-import PIL._tkinter_finder \
    --exclude-module astropy --exclude-module scipy --exclude-module sklearn --exclude-module IPython \
    --exclude-module pandas --exclude-module healpy --exclude-module h5py --exclude-module lal \
    ciclo_sole.py

echo "=== 3/4  Verifica dell'eseguibile (autotest, con i dati già scaricati) ==="
if ! ./dist/CicloSole --autotest > autotest.txt 2>&1; then
    cat autotest.txt
    echo
    echo "L'autotest dell'eseguibile è FALLITO: i dettagli sono in $(pwd)/autotest.txt"
    echo "L'eseguibile non è stato installato."
    rm -rf build CicloSole.spec
    exit 1
fi
cat autotest.txt

echo "=== 4/4  Installazione nella home e icona nel menu ==="
DEST="$HOME/.local/bin"
ICONE="$HOME/.local/share/icons/hicolor/512x512/apps"
mkdir -p "$DEST" "$HOME/.local/share/applications" "$ICONE"
cp ciclo_sole.png "$ICONE/ciclo_sole.png"
gtk-update-icon-cache -q "$HOME/.local/share/icons/hicolor" 2>/dev/null || true
cp dist/CicloSole "$DEST/CicloSole"
chmod +x "$DEST/CicloSole"

# tk.Tk(className="CicloSole") -> classe della finestra "Ciclosole" (solo l'iniziale maiuscola)
SCRIVANIA="$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Scrivania")"
cat > "$HOME/.local/share/applications/ciclo_sole.desktop" <<FINE
[Desktop Entry]
Type=Application
Name=Il ciclo del Sole
Comment=Macchie solari dal 1700, diagramma a farfalla, Nord e Sud, ciclo 25 – © 2026 Edoardo Battistel
Exec=$DEST/CicloSole
Icon=$ICONE/ciclo_sole.png
StartupWMClass=Ciclosole
Terminal=false
Categories=Science;Astronomy;Education;
FINE
chmod +x "$HOME/.local/share/applications/ciclo_sole.desktop"
update-desktop-database -q "$HOME/.local/share/applications" 2>/dev/null || true
if [ -d "$SCRIVANIA" ]; then
    cp "$HOME/.local/share/applications/ciclo_sole.desktop" "$SCRIVANIA/"
    chmod +x "$SCRIVANIA/ciclo_sole.desktop"
    gio set "$SCRIVANIA/ciclo_sole.desktop" metadata::trusted true 2>/dev/null || true
fi

rm -rf build CicloSole.spec
echo
echo "FATTO."
echo "  Eseguibile:  $DEST/CicloSole   (copia anche in $(pwd)/dist/)"
echo "  Avvio:       'Il ciclo del Sole' nel menu o doppio clic sull'icona sulla Scrivania"
echo "               (la prima volta: tasto destro -> 'Consenti avvio')."
echo "  Controllo dell'icona nella barra: xwininfo -root -tree | grep -i ciclosole"
