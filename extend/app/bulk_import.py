"""Feature 7: Bulk URL Import — import from CSV, text, or clipboard."""

import csv
import re
import io
import logging
from typing import List, Dict, Any, Optional
from pathlib import Path

from app.models import ImportBatch, ImportedURL, SessionLocal, init_db
from app.platforms import detect_platform

logger = logging.getLogger(__name__)


def parse_urls_from_text(text: str) -> List[Dict[str, str]]:
    """
    Extract URLs from raw text (pasted from clipboard, chat, etc.).

    Returns list of dicts with url, platform.
    """
    # Match URLs
    url_pattern = re.compile(
        r'https?://[^\s<>"\')\]]+',
        re.IGNORECASE,
    )
    urls = url_pattern.findall(text)

    results = []
    seen = set()
    for url in urls:
        url = url.rstrip(".,;:!?")
        if url in seen:
            continue
        seen.add(url)

        # Only keep e-commerce URLs
        platform = detect_platform(url)
        if platform:
            results.append({"url": url, "platform": platform})

    return results


def parse_urls_from_csv(file_path: str, url_column: str = "") -> List[Dict[str, str]]:
    """
    Read URLs from a CSV file.

    Args:
        file_path: Path to CSV file.
        url_column: Column name containing URLs (auto-detect if empty).

    Returns list of dicts with url, platform.
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"CSV file not found: {file_path}")

    results = []
    with open(path, "r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)

        # Auto-detect URL column
        if not url_column:
            for col in reader.fieldnames or []:
                if any(kw in col.lower() for kw in ["url", "link", "đường dẫn", "链接"]):
                    url_column = col
                    break
            if not url_column:
                # Use first column
                url_column = reader.fieldnames[0] if reader.fieldnames else ""

        for row in reader:
            url = row.get(url_column, "").strip()
            if not url:
                continue

            platform = detect_platform(url)
            if platform:
                results.append({"url": url, "platform": platform})

    return results


def parse_urls_from_file(file_path: str) -> List[Dict[str, str]]:
    """
    Read URLs from a text file (one URL per line).
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    text = path.read_text(encoding="utf-8")
    return parse_urls_from_text(text)


def import_urls(
    urls: List[Dict[str, str]],
    source: str = "text",
    filename: str = "",
    fetch_details: bool = False,
) -> Dict[str, Any]:
    """
    Import a batch of URLs into the database.

    Args:
        urls: List of dicts with url, platform.
        source: Import source (csv, text, clipboard).
        filename: Original filename if applicable.
        fetch_details: Whether to fetch product details immediately.

    Returns:
        Dict with batch_id, total, imported, failed, errors.
    """
    init_db()
    db = SessionLocal()

    try:
        # Create batch
        batch = ImportBatch(
            source=source,
            filename=filename,
            total_urls=len(urls),
        )
        db.add(batch)
        db.flush()  # Get batch ID

        imported = 0
        failed = 0
        errors = []

        for item in urls:
            try:
                imported_url = ImportedURL(
                    batch_id=batch.id,
                    platform=item.get("platform", ""),
                    product_url=item["url"],
                    status="pending",
                )
                db.add(imported_url)

                # Optionally fetch details
                if fetch_details:
                    try:
                        from app.platforms import get_platform
                        platform = get_platform(item.get("platform", "taobao"))
                        result = platform.fetch_product(item["url"])
                        if not result.error:
                            imported_url.product_name = result.product_name
                            imported_url.status = "done"
                        else:
                            imported_url.status = "error"
                            imported_url.error_msg = result.error
                    except Exception as e:
                        imported_url.status = "error"
                        imported_url.error_msg = str(e)

                imported += 1
            except Exception as e:
                failed += 1
                errors.append(f"{item.get('url', '?')}: {e}")

        batch.imported = imported
        batch.failed = failed
        db.commit()

        logger.info("Import batch #%d: %d total, %d imported, %d failed", batch.id, len(urls), imported, failed)

        return {
            "batch_id": batch.id,
            "total": len(urls),
            "imported": imported,
            "failed": failed,
            "errors": errors[:10],  # First 10 errors
        }

    except Exception as e:
        db.rollback()
        logger.error("Import failed: %s", e)
        raise
    finally:
        db.close()


def get_import_batches() -> List[Dict[str, Any]]:
    """Get list of all import batches."""
    init_db()
    db = SessionLocal()
    try:
        batches = db.query(ImportBatch).order_by(ImportBatch.created_at.desc()).all()
        return [
            {
                "id": b.id,
                "source": b.source,
                "filename": b.filename,
                "total": b.total_urls,
                "imported": b.imported,
                "failed": b.failed,
                "created_at": b.created_at.strftime("%Y-%m-%d %H:%M"),
            }
            for b in batches
        ]
    finally:
        db.close()


def get_batch_urls(batch_id: int) -> List[Dict[str, Any]]:
    """Get all URLs in a specific batch."""
    init_db()
    db = SessionLocal()
    try:
        urls = (
            db.query(ImportedURL)
            .filter(ImportedURL.batch_id == batch_id)
            .all()
        )
        return [
            {
                "id": u.id,
                "platform": u.platform,
                "url": u.product_url,
                "name": u.product_name,
                "status": u.status,
                "error": u.error_msg,
            }
            for u in urls
        ]
    finally:
        db.close()
