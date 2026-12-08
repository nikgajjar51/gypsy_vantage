# Gypsy Vantage
Custom Monitoring App for the Gypsy Village Trailer at Tyler Perry Studios

## First-time setup (Windows PowerShell, from this folder)

    python -m venv .venv
    .venv\Scripts\Activate.ps1
    pip install -r requirements.txt
    copy .env.example .env        # then open .env and paste your keys

## Run the dashboard

    python run_dashboard.py       # opens http://127.0.0.1:9000

## Other commands

    python scripts/discover.py                     # dump device list + full snapshots to data/dumps/
    python -m unittest discover -s tests -v        # run the tests (no network or keys needed)

## Where things live

    config/fleet.json       serial -> label / role / set / enabled  (edit when units are swapped)
    config/settings.json    poll interval, port, which charge value to display
    gypsy/ecoflow/          talking to EcoFlow: client.py, normalize.py, status.py
    gypsy/dashboard/        poller.py (background fetch), server.py, static/index.html
    scripts/                one-off tools
    tests/                  tests + real sample snapshots
    data/                   dumps now; database later (git-ignored)

Future integrations get their own package next to gypsy/ecoflow/ (gypsy/solark/, gypsy/unifi/, gypsy/dect/).

## Using it on a phone (same Wi-Fi as this computer)

1. In config/settings.json set "host": "0.0.0.0" and restart.
2. Find this computer's IP (PowerShell: ipconfig) and open http://THAT-IP:9000 on the phone.
3. Allow Python through the Windows firewall if it asks.
There is no login. Anyone on that network can see the page and press Refresh.

## Refresh timing

The server polls EcoFlow every poll_seconds (15). The Refresh button polls immediately,
at most once per manual_refresh_min_gap_s (3). EcoFlow publishes no rate limit; 15 s is the
common community default. Real push updates (MQTT) are the upgrade path.
