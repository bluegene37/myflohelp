# Gene - Dec 12, 2026: Optional CLI script to bulk-ingest a local archive folder into the Triage Queue
import argparse
import os
from pathlib import Path
import sys

# Ensure backend package is importable regardless of cwd
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import db_session
from app.init_db import initialize_database
from app.services.import_pipeline import SUPPORTED_EXTENSIONS, ingest_files_into_triage


def main() -> None:
    parser = argparse.ArgumentParser(description="Bulk import documents into myFLO Help Center Triage Queue")
    parser.add_argument("folder", help="Path to folder containing .docx/.md/.pdf/.html files")
    parser.add_argument("--limit", type=int, default=500, help="Maximum number of files to import")
    parser.add_argument("--batch-name", default="", help="Optional import batch label")
    args = parser.parse_args()

    root = Path(args.folder).expanduser().resolve()
    if not root.exists() or not root.is_dir():
        raise SystemExit(f"Folder not found: {root}")

    initialize_database(seed_welcome=True)
    payload: list[tuple[str, bytes]] = []
    for p in root.rglob("*"):
        if not p.is_file() or p.name.startswith("~$"):
            continue
        if p.suffix.lower() not in SUPPORTED_EXTENSIONS:
            continue
        rel = os.path.relpath(p, root)
        if root.name.isdigit() and len(root.name) == 4:
            rel = os.path.join(root.name, rel)
        payload.append((rel, p.read_bytes()))
        if len(payload) >= args.limit:
            break

    with db_session() as conn:
        admin_row = conn.execute("SELECT id FROM users ORDER BY id ASC LIMIT 1").fetchone()
        admin_id = admin_row["id"] if admin_row else None
        res = ingest_files_into_triage(
            conn=conn,
            files_payload=payload,
            batch_name=args.batch_name or f"CLI Scan: {root.name}",
            source_type="cli_scan",
            user_id=admin_id,
        )
    print(f"Batch #{res['batch_id']} complete: {res['processed_files']} imported, {res['failed_files']} failed.")


if __name__ == "__main__":
    main()
