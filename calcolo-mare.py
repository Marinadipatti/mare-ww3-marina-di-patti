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

def coordinate(file):
    with xr.open_dataset(file) as ds:
        print(ds)
        for nome in ds.data_vars:
            v = ds[nome]
            if "node" in v.dims:
                for dim in v.dims:
                    if dim != "node":
                        v = v.isel({dim: 0})
                return v.values

    raise ValueError("Coordinate non trovate")

lat = coordinate(lat_file)
lon = coordinate(lon_file)

with xr.open_dataset(hs_file) as ds:
    hs = ds["hs"]

    distanza = 6371 * 2 * np.arcsin(
        np.sqrt(
            np.sin(np.radians(lat - LAT) / 2)**2
            + np.cos(np.radians(LAT))
            * np.cos(np.radians(lat))
            * np.sin(np.radians(lon - LON) / 2)**2
        )
    )

    valido = (
        np.isfinite(hs) & (hs >= 0)
    ).all(dim="time").values

    distanza = np.where(valido, distanza, np.inf)

    if not np.isfinite(distanza).any():
        raise ValueError("Nessun nodo marino valido")

    nodo = int(np.argmin(distanza))

    print("\n--- MARINA DI PATTI ---")
    print(f"Nodo: {nodo}")
    print(f"Latitudine: {lat[nodo]:.6f}")
    print(f"Longitudine: {lon[nodo]:.6f}")
    print(f"Distanza: {distanza[nodo]:.3f} km")

    serie = hs.isel(node=nodo).to_series()

    print("\nAltezza onde (metri) - orari UTC:")
    print(serie.to_string())
