# Historical fog dataset

The Phase 2 pipeline uses genuine routine ASOS/METAR observations from the [Iowa Environmental Mesonet archive](https://mesonet.agron.iastate.edu/request/download.phtml?network=CO_ASOS). It requests KDEN, KBJC, KAPA, KEGE, and KASE for 2020–2025 UTC. The prepared manifest records source URLs, weather report counts, hashes, and missing inputs.

From the repository root, install the backend requirements and run:

```sh
python -m dataset.prepare
```

Raw exports are cached under `dataset/raw`. Repeating the command reuses them. Use `--refresh` to retrieve them again. The exporter alone can run with the standard library as `python -m dataset.source`. The compressed training table is written to `dataset/processed/fog_observations.csv.gz`.

The cleaner normalizes units to °C, km/h, mm, meters and percent. It drops rows without valid observation time, METAR or visibility. It selects one routine report per station and UTC hour by feature count, then timestamp. Trace precipitation becomes 0 mm at the modeling resolution. Out-of-range observations become missing, and at least three physical inputs must be present. Training uses median imputation fitted only on the training split. Live predictions require all five physical inputs.

A positive label requires a local fog code (`FG`, `FZFG`, `BCFG`, `PRFG`, or `MIFG`) and reported prevailing visibility at or below 1 km. Reports with valid visibility and no matching fog token are negative for this event, including other visibility hazards. Fog codes, observed visibility, and station identifiers are excluded from the features. The Phase 1 scenario remains in [scenario.py](../backend/app/scenario.py) and is never used for Phase 2 training.
