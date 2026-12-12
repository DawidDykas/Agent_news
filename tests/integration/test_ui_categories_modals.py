"""Integration tests for the category modals."""

import uuid

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete
from sqlalchemy.orm import sessionmaker

from app.db.models import Category
from app.main import app


@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as http_client:
        yield http_client


@pytest.fixture
def empty_category(db_engine):
    session = sessionmaker(bind=db_engine)()
    category = Category(name=f"worker-test-modal-{uuid.uuid4().hex[:8]}")
    session.add(category)
    session.commit()
    category_id = str(category.id)
    session.close()
    try:
        yield category_id
    finally:
        session = sessionmaker(bind=db_engine)()
        session.execute(delete(Category).where(Category.id == category_id))
        session.commit()
        session.close()


async def test_edit_modal_does_not_render_none(client, empty_category) -> None:
    response = await client.get(
        f"/categories/partial?action=category_edit&id={empty_category}",
    )

    assert response.status_code == 200
    assert 'value="None"' not in response.text
    assert ">None<" not in response.text
