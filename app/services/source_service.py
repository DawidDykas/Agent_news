"""Source CRUD, toggling and connectivity validation."""

from uuid import UUID

from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.core.pagination import Page
from app.db.models.source import Source, SourceStatus, SourceType
from app.db.repositories.source import SourceRepository
from app.schemas.source import (
    SourceCreate,
    SourceListItem,
    SourceRead,
    SourceTestRequest,
    SourceTestResult,
    SourceUpdate,
)


class SourceService:
    """Coordinate source queries, validation and fetch settings."""

    def __init__(self, session: Session) -> None:
        """Bind the service to a session and source repository."""
        self.session = session
        self.repo = SourceRepository(session)

    def list_sources(
        self,
        *,
        limit: int = 20,
        offset: int = 0,
        is_active: bool | None = None,
        source_type: SourceType | None = None,
        status: SourceStatus | None = None,
        search: str | None = None,
        category: str | None = None,
        order_by: str | None = None,
    ) -> Page[SourceListItem]:
        """Return one page of sources with optional filters.

        :param limit: Maximum rows to return.
        :param offset: Number of rows to skip.
        :param is_active: Optional active-state filter.
        :param source_type: Optional protocol filter.
        :param status: Optional status filter.
        :param search: Optional case-insensitive name or URL fragment.
        :param category: Optional category filter.
        :param order_by: Optional column name.
        :returns: Page of source list items.
        :rtype: Page[SourceListItem]
        """
        items, total = self.repo.list_with_filters(
            offset=offset,
            limit=limit,
            is_active=is_active,
            source_type=source_type,
            status=status,
            search=search,
            category=category,
            order_by=order_by,
        )

        schema_items = [
            SourceListItem(
                id=item.id,
                name=item.name,
                url=item.url,
                source_type=item.source_type,
                category=item.category,
                status=item.status,
                fetch_interval_minutes=item.fetch_interval_minutes,
                last_fetched_at=item.last_fetched_at,
                last_success_at=item.last_success_at,
                consecutive_failures=item.consecutive_failures,
                max_failures_before_alert=item.max_failures_before_alert,
            )
            for item in items
        ]

        return Page(items=schema_items, total=total, limit=limit, offset=offset)

    def get_source(self, source_id: UUID) -> Source:
        """Fetch a source or raise when it does not exist.

        :param source_id: Source identifier.
        :returns: Source instance.
        :rtype: Source
        :raises NotFoundError: If the source is missing.
        """
        source = self.repo.get(source_id)
        if not source:
            raise NotFoundError("Source", source_id)
        return source

    def get_source_read(self, source_id: UUID) -> SourceRead:
        """Fetch a source as a response schema.

        :param source_id: Source identifier.
        :returns: Serialized source.
        :rtype: SourceRead
        :raises NotFoundError: If the source is missing.
        """
        source = self.get_source(source_id)
        return SourceRead.model_validate(source)

    def create_source(self, data: SourceCreate) -> SourceRead:
        """Create and commit a source after checking URL uniqueness.

        :param data: Source creation payload.
        :returns: Persisted source.
        :rtype: SourceRead
        :raises ConflictError: If the URL is already used.
        """
        existing = self.repo.get_by(url=str(data.url))
        if existing:
            raise ConflictError(
                "Source with this URL already exists",
                details={"url": str(data.url)},
            )

        source = self.repo.create(
            name=data.name,
            url=str(data.url),
            source_type=data.source_type,
            category=data.category,
            fetch_interval_minutes=data.fetch_interval_minutes,
            headers=data.headers,
            selectors=data.selectors,
        )
        self.session.commit()
        return SourceRead.model_validate(source)

    def update_source(self, source_id: UUID, data: SourceUpdate) -> SourceRead:
        """Update a source after checking URL uniqueness.

        :param source_id: Source identifier.
        :param data: Partial update payload.
        :returns: Updated source.
        :rtype: SourceRead
        :raises NotFoundError: If the source is missing.
        :raises ConflictError: If the new URL is already used.
        """
        source = self.get_source(source_id)

        if data.url and str(data.url) != source.url:
            existing = self.repo.get_by(url=str(data.url))
            if existing and existing.id != source_id:
                raise ConflictError(
                    "Source with this URL already exists",
                    details={"url": str(data.url)},
                )

        update_data = data.model_dump(exclude_unset=True)
        if update_data.get("url") is not None:
            update_data["url"] = str(update_data["url"])
        updated = self.repo.update(source, **update_data)
        self.session.commit()
        return SourceRead.model_validate(updated)

    def delete_source(self, source_id: UUID) -> None:
        """Delete a source and commit.

        :param source_id: Source identifier.
        :raises NotFoundError: If the source is missing.
        """
        source = self.get_source(source_id)
        self.repo.delete(source)
        self.session.commit()

    def toggle_source(self, source_id: UUID) -> SourceRead:
        """Switch a source between active and inactive and commit.

        :param source_id: Source identifier.
        :returns: Updated source.
        :rtype: SourceRead
        :raises NotFoundError: If the source is missing.
        """
        source = self.get_source(source_id)
        new_status = (
            SourceStatus.INACTIVE if source.status == SourceStatus.ACTIVE else SourceStatus.ACTIVE
        )
        updated = self.repo.update(source, status=new_status)
        self.session.commit()
        return SourceRead.model_validate(updated)

    def validate_source(self, request: SourceTestRequest) -> SourceTestResult:
        """Probe a source URL without persisting anything.

        :param request: URL plus optional custom headers.
        :returns: Connectivity result with status, content type and preview.
        :rtype: SourceTestResult
        """
        import httpx

        try:
            with httpx.Client(timeout=10.0, follow_redirects=True) as client:
                headers = {"User-Agent": "AgentNews/1.0"}
                if request.headers:
                    headers.update(request.headers)

                response = client.get(str(request.url), headers=headers)
                response.raise_for_status()

                content_type = response.headers.get("content-type", "")
                content_length = len(response.content)

                preview = response.text[:500] if response.text else None

                return SourceTestResult(
                    success=True,
                    status_code=response.status_code,
                    content_type=content_type,
                    content_length=content_length,
                    preview=preview,
                )
        except httpx.HTTPStatusError as e:
            return SourceTestResult(
                success=False,
                status_code=e.response.status_code,
                error=f"HTTP {e.response.status_code}: {e.response.reason_phrase}",
            )
        except httpx.RequestError as e:
            return SourceTestResult(
                success=False,
                error=f"Request failed: {str(e)}",
            )
        except Exception as e:
            return SourceTestResult(
                success=False,
                error=f"Validation error: {str(e)}",
            )
