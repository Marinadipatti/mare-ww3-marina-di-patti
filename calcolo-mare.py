
import requests
import xarray as xr
import numpy as np
from pathlib import Path

LAT = 38.1546565
LON = 14.9657786

run = "2026121400"
base = "https://meteohub.agenziaitaliameteo.it/nwp/ww3/"

def scarica(tipo):
    url = f"{base}{run}/{tipo}/ww3_{run}_surface-0.nc"
    file = Path(f"{tipo}.nc")

    print(f"Download {tipo}...")

    with requests.get(url, stream=True, timeout=180) as r:
        r.raise_for_status()
        with file.open("wb") as f:
            for chunk in r.iter_content(1024 * 1024):
                f.write(chunk)

    return file

hs_file = scarica("HS")
lat_file = scarica("LATITUDE")
lon_file = scarica("LONGITUDE")
dir_file = scarica("DIR")
t01_file = scarica("T01")

with xr.open_dataset(lat_file) as ds:
    lat = ds["latitude"].values

with xr.open_dataset(lon_file) as ds:
    lon = ds["longitude"].values

dlat = np.radians(lat - LAT)
dlon = np.radians(lon - LON)

a = (
    np.sin(dlat / 2)**2
    + np.cos(np.radians(LAT))
    * np.cos(np.radians(lat))
    * np.sin(dlon / 2)**2
)

distanze = 6371 * 2 * np.arcsin(np.sqrt(np.clip(a, 0, 1)))

nodo = int(np.nanargmin(distanze))

print("\n--- MARINA DI PATTI ---")
print("Nodo:", nodo)
print("Latitudine:", lat[nodo])
print("Longitudine:", lon[nodo])
print("Distanza:", round(distanze[nodo], 3), "km")

with xr.open_dataset(hs_file) as hs, \
     xr.open_dataset(dir_file) as direzione, \
     xr.open_dataset(t01_file) as periodo:

    print("\n--- METADATI ---")
    print(hs)
    print(direzione)
    print(periodo)

    risultati = []

    for ds in [hs, direzione, periodo]:
        for nome in ds.data_vars:
            if "node" in ds[nome].dims and "time" in ds[nome].dims:
                print(nome, ds[nome].attrs)
                risultati.append(ds[nome].isel(node=nodo))

    tabella = xr.merge(risultati, join="exact").to_dataframe()

    print("\n--- PREVISIONI MARINE UTC ---")
    print(tabella.to_string())
