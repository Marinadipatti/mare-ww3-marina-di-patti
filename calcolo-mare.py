import requests
import xarray as xr
from pathlib import Path

url = (
    "https://meteohub.agenziaitaliameteo.it/"
    "nwp/ww3/2026121400/HS/"
    "ww3_2026121400_surface-0.nc"
)

file = Path("altezza-onde.nc")

print("Download dati WW3 MEDITA...")

with requests.get(url, stream=True, timeout=180) as r:
    r.raise_for_status()
    with file.open("wb") as f:
        for chunk in r.iter_content(1024 * 1024):
            f.write(chunk)

print("Download completato")

with xr.open_dataset(file) as ds:
    print(ds)
