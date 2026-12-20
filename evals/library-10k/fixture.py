"""Deterministic synthetic inputs and expectations for the G04 benchmark."""
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from uuid import NAMESPACE_URL, uuid5

from django.contrib.auth import get_user_model
from django.db import connection, transaction

from catalog.models import Item, ItemTopic, Source, Topic
from processing.models import DerivedContent
from storage.models import Asset, StorageLocation

ITEMS = 10_000
TOPICS = 1_000
STAMP = datetime(2026, 1, 1, tzinfo=UTC)
COMMON = (
    "phân trang", "nghiên cứu", "tiếng Việt", "tài liệu", "thư viện", "ghi chú",
    "hệ thống", "kiểm tra", "dữ liệu", "tra cứu", "lưu trữ", "phục hồi",
)
RARE = (
    "xylophon", "quasarin", "wombatia", "kintsugir", "zirconia", "nephritin",
    "capybarin", "fennekin", "zitherin", "gondolin", "sitarin", "kookaburrin",
)
CODE_INDICES = (*range(10), 8765, 9999)


def uid(key):
    return uuid5(NAMESPACE_URL, f"https://g04.example.invalid/{key}")


def search_cases():
    return [
        *(("code", f"KTG04TERM{i:05d}", uid(i)) for i in CODE_INDICES),
        *(("common", text, None) for text in COMMON),
        *(("rare", text, uid(i + 20)) for i, text in enumerate(RARE)),
        ("foreign", "lilyprivatefixture", None),
    ]


@transaction.atomic
def seed():
    users = get_user_model()
    if users.objects.exists() or Topic.objects.exists() or Item.objects.exists():
        raise RuntimeError("G04 requires a fresh, migrated benchmark database")
    owner = users.objects.create_user(username="g04-benchmark")
    foreign = users.objects.create_user(username="g04-foreign")
    root = Topic.objects.create(owner=owner, name="Kho G04", node_kind="library")
    leaves = Topic.objects.bulk_create([
        Topic(owner=owner, parent=root, name=f"Thư mục {i:04d}", sort_order=i,
              archived=i == TOPICS - 2)
        for i in range(TOPICS - 1)
    ], batch_size=500)
    foreign_folder = Topic.objects.create(owner=foreign, name="Thư mục riêng")

    items, memberships, sources, assets, locations, derived = [], [], [], [], [], []
    placements = defaultdict(set)
    legacy = set()
    home, shortcut, archived = leaves[0], leaves[1], leaves[-1]
    for i in range(ITEMS):
        # A host folder reaches deep note offsets, with a large set of unfiled
        # notes and many small folders to exercise both explorer streams.
        folder = (
            home if i < 350 else
            None if i < 700 else
            archived if i < 720 else
            leaves[2 + i % (len(leaves) - 3)]
        )
        stamp = STAMP + timedelta(seconds=i // 2)  # UUID tie-breaker is observable.
        topic = COMMON[i % len(COMMON)]
        rare = RARE[i - 20] if 20 <= i < 20 + len(RARE) else ""
        identifier = (
            f"KTG04TERM{i:05d}" if i in CODE_INDICES else f"Bài {i:05d}"
        )
        title = f"{identifier} {topic} {rare}".strip()
        item = Item(
            id=uid(i), owner=owner, kind=Item.Kind.TEXT, title=title,
            note="" if i % 40 == 0 else f"{title}\n" + ("Kho thử tổng hợp. " * 20),
            home_topic=folder, favorite=i % 3 == 0, saved_at=stamp,
            outline_order=i // 2,
            parent_item_id=uid(0) if 1 <= i < 16 else None,
        )
        items.append(item)
        if folder and i % 11 == 0:
            legacy.add(item.pk)
        if folder and item.pk not in legacy:
            placements[item.pk].add(folder.pk)
        if i % 9 == 0 and folder is not None and folder != archived:
            placements[item.pk].add(shortcut.pk)
        for topic_id in sorted(placements[item.pk]):
            memberships.append(ItemTopic(item=item, topic_id=topic_id, origin="user"))
        if i % 5 == 0:
            url = f"https://example.invalid/g04/{i}"
            sources.append(Source(
                item=item, original_url=url, canonical_url=url, identity_hash=f"{i:064x}",
            ))
        if i % 10 == 0:
            asset = Asset(id=uid(f"asset/{i}"), item=item, mime="text/plain",
                          original_filename=f"g04-{i}.txt")
            assets.append(asset)
            locations.append(StorageLocation(
                asset=asset, status="verified", verified_at=STAMP, provider_file_id=f"g04-fixture-{i}",
            ))
        if i % 40 == 0:
            for kind, status, text in (
                ("ocr", "active", "Đoạn OCR có hiệu lực"),
                ("transcript", "stale", "Đoạn chép cũ không xuất hiện"),
                ("transcript", "active", "Bản chép có hiệu lực"),
            ):
                derived.append(DerivedContent(
                    item=item, kind=kind, status=status, text=text,
                    processor="fixture", processor_version="1", input_hash=f"{i:064x}",
                ))

    # A deleted item of the same owner and a foreign item attached to a local
    # folder are deliberate negative controls outside the 10,000 active Items.
    deleted = Item(id=uid("deleted"), owner=owner, kind="text", title="G04 đã xóa",
                   home_topic=home, saved_at=STAMP, deleted_at=STAMP,
                   parent_item_id=uid(0))
    private = Item(id=uid("foreign"), owner=foreign, kind="text",
                   title="lilyprivatefixture", home_topic=home, saved_at=STAMP,
                   parent_item_id=uid(0))
    Item.objects.bulk_create([*items, deleted, private], batch_size=500)
    Item.objects.update(updated_at=STAMP)
    ItemTopic.objects.bulk_create([
        *memberships, ItemTopic(item=deleted, topic=home),
        ItemTopic(item=private, topic=home),
    ], batch_size=500)
    Source.objects.bulk_create(sources, batch_size=500)
    Asset.objects.bulk_create(assets, batch_size=500)
    StorageLocation.objects.bulk_create(locations, batch_size=500)
    DerivedContent.objects.bulk_create(derived, batch_size=500)

    tree_ids = {root.pk, *(folder.pk for folder in leaves if not folder.archived)}
    visible = [
        item for item in items
        if item.home_topic_id in tree_ids or placements[item.pk] & tree_ids
    ]
    visible_ids = {item.pk for item in visible}
    unfiled = [item for item in items if item.pk not in visible_ids]
    # Build an independent expectation from seeded data, without calling
    # the catalog query, tree traversal, or explorer service.
    scopes = {
        "library": items,
        "library_tree": visible,
        "library_favorite": [item for item in items if item.favorite],
        "library_unfiled": unfiled,
        "library_deleted": [deleted],
        "library_unclassified": [item for item in items if not placements[item.pk]],
    }
    regular = {
        name: sorted(rows, key=lambda item: (-item.saved_at.timestamp(), item.pk))
        for name, rows in scopes.items()
    }
    def note_order(item):
        return item.outline_order, item.pk

    children = {
        folder.pk: sorted([
            item for item in items
            if item.home_topic_id == folder.pk or folder.pk in placements[item.pk]
        ], key=note_order)
        for folder in (home, shortcut)
    }
    direct_counts = defaultdict(int)
    for item in items:
        for topic_id in placements[item.pk] | {item.home_topic_id}:
            direct_counts[topic_id] += 1
    return {
        "owner": owner, "foreign": foreign, "foreign_folder": foreign_folder,
        "root": root, "home": home, "shortcut": shortcut, "archived": archived,
        "active_folders": [folder for folder in leaves if not folder.archived],
        "library_scopes": regular, "explorer_notes": children,
        "unfiled": sorted(unfiled, key=note_order),
        "root_notes": sorted(
            [item for item in unfiled if not item.parent_item_id], key=note_order,
        ),
        "outline": sorted([item for item in items if item.parent_item_id == uid(0)],
                          key=note_order),
        "direct_counts": direct_counts,
        "legacy_ids": legacy,
        "membership_count": len(memberships),
    }


def vacuum_analyze():
    # Keep bulk-insert GIN pending lists and planner stats comparable even if
    # the two catalog implementations take different times before searching.
    with connection.cursor() as cursor:
        cursor.execute("VACUUM (ANALYZE)")
