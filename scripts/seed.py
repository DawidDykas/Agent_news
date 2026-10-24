import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.config import get_settings
from app.db.session import SessionLocal
from app.services.category_service import CategoryService


def main() -> None:
    get_settings()

    db = SessionLocal()
    try:
        service = CategoryService(db)
        created = service.seed_default_categories()
        db.commit()
        for _cat in created:
            pass
    except Exception:
        db.rollback()
        sys.exit(1)
    finally:
        db.close()


if __name__ == "__main__":
    main()
