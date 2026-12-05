def test_home_page(client):
    response = client.get("/")

    assert response.status_code == 200
    assert b"Academic Course & Schedule Planner" in response.data


def test_session_configuration(app):
    assert app.config["TESTING"] is True
    assert app.config["SESSION_COOKIE_HTTPONLY"] is True
    assert app.config["SESSION_COOKIE_SAMESITE"] == "Lax"