from django.test import Client

client = Client()


def test_openapi_schema_documents_cart_total():
    response = client.get("/api/schema/?format=json")
    assert response.status_code == 200
    schema = response.json()
    assert list(schema["paths"]) == ["/cart/total"]
    operation = schema["paths"]["/cart/total"]["post"]
    assert set(operation["responses"]) == {"200", "400", "404", "422"}


def test_swagger_ui_is_served():
    response = client.get("/api/docs/")
    assert response.status_code == 200
    assert b"swagger" in response.content.lower()
