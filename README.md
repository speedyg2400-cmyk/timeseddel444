# Containercare Time – digital timeseddel

Webapp til Mike Bondesen for Containercare.

## Funktioner
- Lønperioder skifter automatisk fra d. 21 til d. 20 hver måned.
- Digital registrering dag for dag.
- Ind- og udstempling i nærmeste kvarter.
- Pause i minutter.
- Overtid 50% og 100% med tidspunkt fra/til.
- Automatisk optælling af normal tid, pause, overtid 50% og overtid 100%.
- Printvenlig timeseddel for hele lønperioden.
- Historik med alle lønperioder, der kan printes igen.
- SQLite database gemt på disk.
- Klar til Render med persistent disk.

## Kør lokalt
```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Åbn derefter:

```text
http://localhost:5000
```

## GitHub
```bash
git init
git add .
git commit -m "Initial Containercare timesheet app"
git branch -M main
git remote add origin DIN_GITHUB_REPO_URL
git push -u origin main
```

## Render
1. Opret en ny GitHub repository og upload filerne.
2. Log ind på Render.
3. Vælg **New +** → **Blueprint**.
4. Vælg dit repository.
5. Render læser `render.yaml` og opretter web service med disk.
6. Når den er deployed, åbner du Render-linket i browseren.

Databasen gemmes i `/var/data/timesheets.sqlite3` via Render Disk.

## Backup
Klik på **Backup** i topmenuen for at downloade SQLite-databasen.
