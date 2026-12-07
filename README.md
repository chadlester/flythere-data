# flythere-data

Airport data for the FlyThere iPhone app, rebuilt automatically from public sources.

Every day a GitHub Actions job ([`.github/workflows/airports.yml`](.github/workflows/airports.yml))
works out which FAA 28-day cycle is in effect. When there's a cycle it hasn't published yet, it
downloads the FAA NASR airport and frequency files, the FAA d-TPP chart index and the OurAirports
files, runs [`tools/build_airports.py`](tools/build_airports.py), and publishes a release named
`cycle-YYNN` holding:

| File | What it is |
| --- | --- |
| `airports.tsv.deflate` | Every airport: identifier, name, position, longest runway |
| `airport-info.tsv.deflate` | FAA airports: runways and their ends, frequencies, fuel, remarks |
| `diagrams.tsv.deflate` | The FAA airport-diagram PDF for each airport that has one |
| `manifest.json` | Data date, cycle and the SHA-256 of each file |

The app reads `releases/latest/download/manifest.json` over Wi-Fi and installs the files only
after checking them.

To rebuild by hand: Actions tab → Rebuild airport data → Run workflow.

Sources: [FAA NASR subscription](https://www.faa.gov/air_traffic/flight_info/aeronav/aero_data/NASR_Subscription/),
[FAA d-TPP](https://www.faa.gov/air_traffic/flight_info/aeronav/digital_products/dtpp/),
[OurAirports](https://ourairports.com/data/) (public domain). Not for navigation.
