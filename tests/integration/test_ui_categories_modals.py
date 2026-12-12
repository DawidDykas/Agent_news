"""Integration tests for the category modals."""

import uuid

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete
from sqlalchemy.orm import sessionmaker

from app.db.models import Category
from app.main import app


@pytest.fixture
async def client(auth_cookies):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as http_client:
        http_client.cookies.update(auth_cookies)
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


async def test_seed_returns_the_grid_and_a_toast(client, db_engine) -> None:
    from app.ui.csrf import COOKIE_NAME

    await client.get("/dashboard")
    headers = {"X-CSRF-Token": client.cookies[COOKIE_NAME]}

    response = await client.post("/categories/seed", headers=headers)

    assert response.status_code == 200
    assert 'id="categories-grid"' in response.text
    assert "[{" not in response.text
    trigger = response.headers["HX-Trigger"]
    assert "showToast" in trigger
    assert "categoriesUpdated" not in trigger
