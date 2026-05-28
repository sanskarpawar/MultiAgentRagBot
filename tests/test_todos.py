def test_todo_crud(client, auth_headers):
    create = client.post(
        "/todos",
        headers=auth_headers,
        json={"title": "Buy milk", "description": "2% organic"},
    )
    assert create.status_code == 201
    task = create.json()
    assert task["title"] == "Buy milk"
    task_id = task["id"]

    listing = client.get("/todos", headers=auth_headers)
    assert listing.status_code == 200
    assert len(listing.json()) == 1

    update = client.put(
        f"/todos/{task_id}",
        headers=auth_headers,
        json={"completed": True},
    )
    assert update.status_code == 200
    assert update.json()["completed"] is True

    delete = client.delete(f"/todos/{task_id}", headers=auth_headers)
    assert delete.status_code == 204

    listing_after = client.get("/todos", headers=auth_headers)
    assert listing_after.json() == []
