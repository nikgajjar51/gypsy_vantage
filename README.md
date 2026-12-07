# Gypsy Vantage

Monitoring for the Gypsy trailer. Phase 1: live status of the cart EcoFlow Delta 2 Max units.
Later: SolArk, UniFi, DECT comms.

## First-time setup (Windows PowerShell, from this folder)

    python -m venv .venv
    .venv\Scripts\Activate.ps1
    pip install -r requirements.txt
    copy .env.example .env        # then open .env and paste your keys

## Run the dashboard

    python run_dashboard.py       # opens http://127.0.0.1:8765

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
