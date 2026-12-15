#!/usr/bin/env bash
# Consistent copy of the SQLite database inside the data volume (the EBS snapshot then backs it up).
set -euo pipefail
docker exec shorts-studio-app-1 python -c "
import sqlite3
src = sqlite3.connect('/data/studio.db')
dst = sqlite3.connect('/data/studio-backup.db')
src.backup(dst)
dst.close(); src.close()
print('backup ok')
"
