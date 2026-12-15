
import requests
import xarray as xr
import numpy as np
import re
from pathlib import Path
from tempfile import TemporaryDirectory

BASE = "https://meteohub.agenziaitaliameteo.it/nwp/ww3/"
LAT = 38.15775680541992
LON = 14.969147682189941

session = requests.Session()
r = session.get(BASE, timeout=60)
r.raise_for_status()

runs = sorted(set(re.findall(r"\b\d{10}\b", r.text)), reverse=True)

with TemporaryDirectory() as tmp:
    files = {}

    for run in runs:
        try:
            for tipo in ["LATITUDE", "LONGITUDE"]:
                nome = f"ww3_{run}_surface-0.nc"
                url = f"{BASE}{run}/{tipo}/{nome}"
                r = session.get(url, timeout=180)
                r.raise_for_status()

                file = Path(tmp) / f"{tipo}.nc"
                file.write_bytes(r.content)
                files[tipo] = file

            with xr.open_dataset(files["LATITUDE"]) as ds:
                lat = ds["latitude"].values.ravel()

            with xr.open_dataset(files["LONGITUDE"]) as ds:
                lon = ds["longitude"].values.ravel()

            break

        except Exception as e:
            print("Ciclo non disponibile:", run, e)

    else:
        raise RuntimeError("Nessuna griglia disponibile")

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

    indici = np.argsort(distanze)

    print("\nCICLO:", run)
    print("\nNODI MARINI PIU VICINI")
    print("Nodo | Latitudine | Longitudine | Distanza km")

    for i in indici[:25]:
        print(
            f"{i} | {lat[i]:.6f} | "
            f"{lon[i]:.6f} | {distanze[i]:.3f}"
        )

    print("\nNODI ENTRO DIVERSE DISTANZE")

    for km in [1, 2, 3, 5, 10]:
        print(f"Entro {km} km: {np.sum(distanze <= km)} nodi")
