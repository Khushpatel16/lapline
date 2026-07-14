from app.config import Settings


def test_cors_star():
    s = Settings(cors_origins="*")
    assert s.cors_origin_list == ["*"]


def test_cors_list():
    s = Settings(cors_origins="https://a.app, https://b.app")
    assert s.cors_origin_list == ["https://a.app", "https://b.app"]


def test_openf1_api_key_optional():
    s = Settings(openf1_api_key=None)
    assert s.openf1_api_key is None
    s2 = Settings(openf1_api_key="secret")
    assert s2.openf1_api_key == "secret"
