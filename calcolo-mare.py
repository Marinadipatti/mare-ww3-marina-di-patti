
import requests
import xarray as xr
import numpy as np
import pandas as pd
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import datetime, timezone

LAT = 38.1546565
LON = 14.9657786

BASE = "https://meteohub.agenziaitaliameteo.it/nwp/ww3/"
TIPI = ["HS", "DIR", "T01", "LATITUDE", "LONGITUDE"]

session = requests.Session()

# Ricerca dell'ultimo ciclo disponibile
r = session.get(BASE, timeout=60)
r.raise_for_status()

runs = sorted(
    set(re.findall(r'href="(\d{10})/"', r.text)),
    reverse=True
)

run = None

for candidato in runs[:3]:
    completo = True

    for tipo in TIPI:
        url = f"{BASE}{candidato}/{tipo}/"
        risposta = session.get(url, timeout=60)
        nome = f"ww3_{candidato}_surface-0.nc"

        if risposta.status_code != 200 or nome not in risposta.text:
            completo = False
            break

    if completo:
        run = candidato
        break

if run is None:
    raise RuntimeError("Nessun ciclo completo disponibile")

print("Ciclo selezionato:", run)

with TemporaryDirectory() as cartella:

    def scarica(tipo):
        url = f"{BASE}{run}/{tipo}/ww3_{run}_surface-0.nc"
        file = Path(cartella) / f"{tipo}.nc"

        print("Download", tipo)

        with session.get(url, stream=True, timeout=180) as r:
            r.raise_for_status()

            with file.open("wb") as f:
                for chunk in r.iter_content(1024 * 1024):
                    f.write(chunk)

        return file

    files = {tipo: scarica(tipo) for tipo in TIPI}

    with xr.open_dataset(files["LATITUDE"]) as ds:
        lat = ds["latitude"].values

    with xr.open_dataset(files["LONGITUDE"]) as ds:
        lon = ds["longitude"].values

    dlat = np.radians(lat - LAT)
    dlon = np.radians(lon - LON)

    a = (
        np.sin(dlat / 2)**2
        + np.cos(np.radians(LAT))
        * np.cos(np.radians(lat))
        * np.sin(dlon / 2)**2
    )

    distanze = 6371 * 2 * np.arcsin(
        np.sqrt(np.clip(a, 0, 1))
    )

    nodo = int(np.nanargmin(distanze))

    print("Nodo:", nodo)
    print("Distanza:", round(distanze[nodo], 3), "km")

    risultati = []

    for tipo, nome in [
        ("HS", "hs"),
        ("DIR", "dir"),
        ("T01", "t01")
    ]:
        with xr.open_dataset(files[tipo]) as ds:
            print(nome, ds[nome].attrs)
            risultati.append(
                ds[nome].isel(node=nodo).load()
            )

    tabella = xr.merge(
        risultati,
        join="exact",
        compat="no_conflicts"
    ).to_dataframe()

    dati = []

    inizio = pd.to_datetime(
        run, format="%Y%m%d%H", utc=True
    )

    for ora, valori in tabella.iterrows():

        utc = pd.Timestamp(ora).tz_localize("UTC")

        if utc < inizio:
            continue

        locale = utc.tz_convert("Europe/Rome")

        hs = float(valori["hs"])
        direzione = float(valori["dir"])
        periodo = float(valori["t01"])

        if not np.all(np.isfinite([hs, direzione, periodo])):
            continue

        if hs < 0 or periodo < 0 or not 0 <= direzione <= 360:
            continue

        dati.append({
            "ora": locale.isoformat(),
            "altezza": round(hs, 3),
            "direzione": round(direzione % 360, 1),
            "periodo": round(periodo, 2)
        })

    if not dati:
        raise RuntimeError("Nessuna previsione valida")

    output = {
        "fonte": "ItaliaMeteo-ARPAE",
        "modello": "WW3 MEDITA",
        "licenza": "CC BY 4.0",
        "localita": "Marina di Patti",
        "ciclo": run,
        "aggiornamento": datetime.now(timezone.utc).isoformat(),
        "nodo": nodo,
        "latitudine": float(lat[nodo]),
        "longitudine": float(lon[nodo]),
        "distanza_km": round(float(distanze[nodo]), 3),
        "previsioni": dati
    }

    temporaneo = Path("mare.json.tmp")

    temporaneo.write_text(
        json.dumps(
            output,
            ensure_ascii=False,
            indent=2,
            allow_nan=False
        ),
        encoding="utf-8"
    )

    temporaneo.replace("mare.json")

    print("File mare.json generato")
    print("Previsioni orarie:", len(dati))
    print(json.dumps(dati[:12], indent=2))
