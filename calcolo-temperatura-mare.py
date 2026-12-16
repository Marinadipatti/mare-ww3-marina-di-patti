
import os
import json
import numpy as np
import copernicusmarine
from pathlib import Path
from datetime import datetime, timedelta, timezone

LAT = 38.1577568
LON = 14.9691477

oggi = datetime.now(timezone.utc)
inizio = oggi - timedelta(days=7)

ds = copernicusmarine.open_dataset(
    dataset_id="cmems_obs-sst_med_phy_nrt_l4-0.01deg_P1D-m",
    variables=["analysed_sst"],
    minimum_longitude=14.95,
    maximum_longitude=14.99,
    minimum_latitude=38.14,
    maximum_latitude=38.18,
    start_datetime=inizio.strftime("%Y-%m-%dT00:00:00"),
    end_datetime=oggi.strftime("%Y-%m-%dT00:00:00"),
    username=os.environ["COPERNICUSMARINE_SERVICE_USERNAME"],
    password=os.environ["COPERNICUSMARINE_SERVICE_PASSWORD"]
)

try:
    sst = ds["analysed_sst"].load()
finally:
    ds.close()

risultato = None

for data in sorted(sst.time.values, reverse=True):
    griglia = sst.sel(time=data).squeeze()

    lat = griglia.latitude.values
    lon = griglia.longitude.values

    xx, yy = np.meshgrid(lon, lat)

    valori = griglia.transpose(
        "latitude", "longitude"
    ).values

    distanza = 111.195 * np.sqrt(
        (yy - LAT)**2 +
        ((xx - LON) * np.cos(np.radians(LAT)))**2
    )

    distanza = np.where(
        np.isfinite(valori), distanza, np.inf
    )

    if not np.isfinite(distanza).any():
        continue

    i, j = np.unravel_index(
        np.argmin(distanza), distanza.shape
    )

    temperatura = float(valori[i, j]) - 273.15

    risultato = {
        "fonte": "Copernicus Marine - CNR",
        "localita": "Marina di Patti",
        "parametro": "Temperatura superficiale del mare",
        "temperatura": round(temperatura, 2),
        "unita": "°C",
        "data": str(data)[:10],
        "latitudine": round(float(lat[i]), 6),
        "longitudine": round(float(lon[j]), 6),
        "distanza_nodo_ww3_km": round(
            float(distanza[i, j]), 3
        ),
        "aggiornamento": oggi.isoformat()
    }

    break

if risultato is None:
    raise RuntimeError(
        "Nessuna temperatura valida negli ultimi 7 giorni"
    )

temporaneo = Path("temperatura-mare.tmp")

temporaneo.write_text(
    json.dumps(
        risultato,
        ensure_ascii=False,
        indent=2,
        allow_nan=False
    ),
    encoding="utf-8"
)

temporaneo.replace("temperatura-mare.json")

print(json.dumps(
    risultato,
    ensure_ascii=False,
    indent=2
))
