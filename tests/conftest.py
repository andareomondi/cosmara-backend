import pytest
from rest_framework.test import APIClient


@pytest.fixture
def api():
    return APIClient()


@pytest.fixture
def customer(db):
    from apps.accounts.models import User

    return User.objects.create_user(email="customer@example.com", password="StrongPass!234", full_name="Ada Kamau",
                                    role="customer")


@pytest.fixture
def super_admin(db):
    from apps.accounts.models import User

    return User.objects.create_user(email="admin@example.com", password="StrongPass!234", role="super_admin", is_staff=True)
