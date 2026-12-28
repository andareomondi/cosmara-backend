from unittest import mock

from apps.storage import services


def test_delete_only_touches_public_folder_urls():
    calls = []
    fake = mock.Mock()
    fake.delete.side_effect = lambda key: calls.append(key)
    with mock.patch.object(services, "backend", return_value=fake):
        deleted = services.delete_public_urls([
            "https://cdn.example.com/cars/a.webp",
            "https://cdn.example.com/bucket/gallery/b.jpg?x=1",
            "https://cdn.example.com/partner-private/c.webp",
            "https://evil.example.com/random/d.png",
        ])
    assert deleted == 2
    assert calls == ["cars/a.webp", "gallery/b.jpg"]
