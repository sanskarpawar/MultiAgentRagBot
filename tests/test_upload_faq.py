def test_upload_faq_success(client, auth_headers, sample_faq_xlsx, monkeypatch):
    def fake_embed(texts):
        return [[0.1, 0.2, 0.3] for _ in texts]

    monkeypatch.setattr(
        "app.services.embedding_service.EmbeddingService.embed_documents",
        lambda self, texts: fake_embed(texts),
    )
    monkeypatch.setattr(
        "app.services.embedding_service.EmbeddingService.embed_query",
        lambda self, text: [0.1, 0.2, 0.3],
    )

    response = client.post(
        "/upload-faq",
        headers=auth_headers,
        files={
            "file": (
                "faq.xlsx",
                sample_faq_xlsx,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["ingested_count"] == 2
    assert data["collection"] == "faq"


def test_upload_faq_requires_auth(client, sample_faq_xlsx):
    response = client.post(
        "/upload-faq",
        files={
            "file": (
                "faq.xlsx",
                sample_faq_xlsx,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert response.status_code == 401
