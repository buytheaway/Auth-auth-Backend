MOCK_ITEMS = [
    {"id": 1, "name": "Demo Item A", "owner_id": 1},
    {"id": 2, "name": "Demo Item B", "owner_id": 2},
]


def next_mock_id() -> int:
    if not MOCK_ITEMS:
        return 1
    return max(item["id"] for item in MOCK_ITEMS) + 1
