
import requests
import xarray as xr
import numpy as np
import pandas as pd
import re
from pathlib import Path
from tempfile import TemporaryDirectory

BASE = "https://meteohub.agenziaitaliameteo.it/nwp/ww3/"

PUNTI = {
    "San Giorgio": (38.1750, 14.9430),
    "Marina di Patti": (38.1577568, 14.9691477),
    "Mongiove": (38.1530, 15.0080),
    "Capo Tindari": (38.1510, 15.0520)
}

TIPI = ["LATITUDE", "LONGITUDE", "HS", "DIR", "T01"]

session = requests.Session()
r = session.get(BASE, timeout=60)
r.raise_for_status()

runs = sorted(
    set(re.findall(r"\b\d{10}\b", r.text)),
    reverse=True
)

with TemporaryDirectory() as tmp:

    for run in runs:
        try:
            files = {}

            for tipo in TIPI:
                nome = f"ww3_{run}_surface-0.nc"
                url = f"{BASE}{run}/{tipo}/{nome}"

                r = session.get(url, timeout=180)
                r.raise_for_status()

                file = Path(tmp) / f"{tipo}.nc"
                file.write_bytes(r.content)
                files[tipo] = file

            break

        except Exception as e:
            print("Ciclo non disponibile:", run, e)

    else:
        raise RuntimeError("Nessun ciclo disponibile")

    with xr.open_dataset(files["LATITUDE"]) as ds:
        lat = ds["latitude"].values.ravel()

    with xr.open_dataset(files["LONGITUDE"]) as ds:
        lon = ds["longitude"].values.ravel()

    nodi = {}

    print("\nCICLO:", run)
    print("\nPOSIZIONE DEI NODI SELEZIONATI")

    for nome, (LAT, LON) in PUNTI.items():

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
        nodi[nome] = nodo

        print(
            f"{nome}: nodo {nodo}, "
            f"lat {lat[nodo]:.6f}, "
            f"lon {lon[nodo]:.6f}, "
            f"distanza {distanze[nodo]:.3f} km"
        )

    risultati = []

    for tipo, variabile in [
        ("HS", "hs"),
        ("DIR", "dir"),
        ("T01", "t01")
    ]:
        with xr.open_dataset(files[tipo]) as ds:
            for nome, nodo in nodi.items():
                dati = ds[variabile].isel(node=nodo).load()
                dati = dati.rename(f"{nome} - {variabile}")
                risultati.append(dati)

    tabella = xr.merge(
        risultati, join="exact"
    ).to_dataframe()

    tabella.index = pd.to_datetime(
        tabella.index, utc=True
    ).tz_convert("Europe/Rome")

    tabella = tabella[
        tabella.index >= pd.Timestamp.now(tz="Europe/Rome")
    ]

    for variabile, titolo in [
        ("hs", "ALTEZZA ONDE (m)"),
        ("dir", "DIREZIONE ONDE (gradi)"),
        ("t01", "PERIODO ONDE (s)")
    ]:
        colonne = [
            f"{nome} - {variabile}"
            for nome in PUNTI
        ]

        print("\n" + titolo)
        print(
            tabella[colonne]
            .iloc[:48:3]
            .round(2)
            .to_string()
        )
