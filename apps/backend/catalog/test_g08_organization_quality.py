"""G08: real PostgreSQL worker/API measurement and decision safety regressions."""
import json
from collections import Counter
from copy import deepcopy
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.db import connection
from django.forms.models import model_to_dict
from django.test import SimpleTestCase, TestCase

from jobs.models import Job

from .explorer import place
from .models import (
    Assignment, Item, ItemProject, ItemTag, ItemTopic, ItemTopicExclusion,
    Project, RelatedItem, Tag, Topic,
)
from .organization import OrganizationService
from .organization_evaluation import (
    blank_review, corpus_hash, labels, load_corpus, score, source_anchor_report,
)
from .organization_job import organize_item
from .organization_review import REJECT_SESSION_KEY, decide, review, undo
from .organization_rules import LexicalSimilarity


def run_job(item):
    job = Job.objects.create(kind="organize", item=item, idempotency_key="g08:" + uuid4().hex)
    organize_item(job)
    item.refresh_from_db()


class G08ScoringTests(SimpleTestCase):
    def setUp(self):
        self.corpus = load_corpus()
        self.review = blank_review(self.corpus)
        self.ids = [r["id"] for r in self.corpus["items"]]
        self.topic = "topic:" + self.corpus["items"][0]["source_topic"]
        self.project = next(s for s in sorted(labels(self.corpus)) if s.startswith("project:"))
        self.predictions = {
            "schema": 1, "corpus_sha256": corpus_hash(self.corpus),
            "items": [
                {"id": item_id, "auto": [], "related_top5": [], "classification_status": "unclassified"}
                for item_id in self.ids
            ],
        }

    def attest(self):
        self.review.update(reviewer_id="test-only", reviewed_at="2026-12-17T00:00:00+00:00",
                           attest_before_results=True)

    def test_locked_public_corpus_and_blind_packet(self):
        self.assertEqual(len(self.ids), 40)
        self.assertEqual(len({r["source_article"] for r in self.corpus["items"]}), 20)
        self.assertEqual(set(Counter(r["source_article"] for r in self.corpus["items"]).values()), {2})
        self.assertEqual(self.corpus["source"]["license"], "CC BY-SA 4.0")
        self.assertEqual(self.review["source_attribution"]["license"], "CC BY-SA 4.0")
        for row in self.review["items"]:
            self.assertEqual(set(row), {"id", "text", "assignments", "related"})
            self.assertIsNone(row["assignments"])
            self.assertIsNone(row["related"])

    def test_blank_is_not_negative_gold(self):
        self.predictions["items"][0]["auto"] = [self.topic]
        result = score(self.corpus, self.predictions, self.review)
        self.assertEqual(result["status"], "NOT_RUN")
        for name in ("assignment_precision", "items_requiring_correction", "related_precision_at5"):
            self.assertIsNone(result[name]["value"])
        self.assertIsNone(result["minimum_label_edit_operations"])
        self.assertEqual(result["items_without_auto_assignment"]["numerator"], 39)

    def test_partial_and_explicit_empty_gold_and_denominators(self):
        self.attest()
        a, b, c = self.review["items"][:3]
        a.update(assignments=[self.topic], related=[self.ids[1]])
        b.update(assignments=[], related=[])
        c.update(assignments=[self.topic], related=None)
        self.predictions["items"][0].update(auto=[self.topic, self.project],
                                           related_top5=[self.ids[1], self.ids[2]])
        self.predictions["items"][1].update(auto=[self.project], related_top5=[self.ids[0]])
        self.predictions["items"][3]["auto"] = [self.project]  # unreviewed: not false gold
        result = score(self.corpus, self.predictions, self.review)
        self.assertEqual(result["assignment_review_status"], "PARTIAL_REVIEW")
        self.assertEqual(result["assignment_precision"]["value"], 1 / 3)
        self.assertEqual(result["assignment_recall"]["value"], 1 / 2)
        self.assertEqual(result["eligible_item_coverage"]["value"], 1 / 2)
        self.assertEqual(result["false_project_assignments"]["value"], 1)
        self.assertEqual(result["false_project_assignments"]["denominator"], 2)
        self.assertEqual(result["items_requiring_correction"]["numerator"], 3)
        self.assertEqual(result["minimum_label_edit_operations"], 3)
        self.assertEqual(result["related_precision_at5"]["value"], 1 / 3)
        self.assertEqual(result["related_recall_at5"]["value"], 1)
        self.assertEqual(result["related_hit_rate_at5"]["denominator"], 1)

    def test_coverage_is_not_precision(self):
        self.attest()
        self.review["items"][0]["assignments"] = [self.topic]
        self.predictions["items"][0]["auto"] = [self.project]
        result = score(self.corpus, self.predictions, self.review)
        self.assertEqual(result["status"], "PARTIAL_REVIEW")
        self.assertEqual(result["related_review_status"], "NOT_RUN")
        self.assertEqual(result["eligible_item_coverage"]["value"], 1)
        self.assertEqual(result["correct_eligible_item_coverage"]["value"], 0)
        self.assertEqual(result["assignment_precision"]["value"], 0)

    def test_fail_closed_invalid_inputs(self):
        changes = [
            ("hash", lambda r: r.update(corpus_sha256="bad")),
            ("text", lambda r: r["items"][0].update(text="changed")),
            ("unknown label", lambda r: r["items"][0].update(assignments=["topic:unknown"])),
            ("duplicate peer", lambda r: r["items"][0].update(related=[self.ids[1]] * 2)),
            ("self peer", lambda r: r["items"][0].update(related=[self.ids[0]])),
            ("no attestation", lambda r: r["items"][0].update(assignments=[])),
            ("duplicate ID", lambda r: r["items"].append(r["items"][0])),
        ]
        for name, change in changes:
            with self.subTest(name=name):
                packet = deepcopy(self.review)
                change(packet)
                with self.assertRaises(ValueError):
                    score(self.corpus, self.predictions, packet)
        predictions = deepcopy(self.predictions)
        predictions["items"][0]["related_top5"] = self.ids[1:7]
        with self.assertRaises(ValueError):
            score(self.corpus, predictions, self.review)

    def test_source_anchor_is_positive_only(self):
        a = self.corpus["items"][0]
        peer = next(r["id"] for r in self.corpus["items"]
                    if r["source_article"] == a["source_article"] and r["id"] != a["id"])
        self.predictions["items"][0].update(auto=[self.topic], related_top5=[peer])
        result = source_anchor_report(self.corpus, self.predictions)
        self.assertEqual(result["source_topic_anchor_recall"]["numerator"], 1)
        self.assertEqual(result["same_article_anchor_hit_at5"]["numerator"], 1)
        self.assertNotIn("assignment_precision", result)


class G08PostgresMeasurementTests(TestCase):
    def test_holdout_worker_and_related_endpoint_without_gold(self):
        self.assertEqual(connection.vendor, "postgresql")
        corpus = load_corpus()
        owner = get_user_model().objects.create_user(username="g08-holdout")
        self.client.force_login(owner)
        groups = (
            ("topics", "topic", Topic, ItemTopic),
            ("tags", "tag", Tag, ItemTag),
            ("projects", "project", Project, ItemProject),
        )
        for field, _, model, _ in groups:
            for name in corpus["taxonomy"][field]:
                model.objects.create(owner=owner, name=name)
        items = {
            row["id"]: Item.objects.create(owner=owner, kind=Item.Kind.TEXT,
                                           title=row["id"], note=row["text"])
            for row in corpus["items"]
        }
        for item in items.values():
            run_job(item)
        id_by_pk = {str(item.pk): key for key, item in items.items()}
        results = []
        for key, item in items.items():
            auto = []
            for _, kind, _, model in groups:
                auto.extend(
                    f"{kind}:{name}" for name in model.objects.filter(
                        item=item, origin=Assignment.Origin.AUTO,
                    ).values_list(f"{kind}__name", flat=True)
                )
            response = self.client.get(f"/api/v1/items/{item.pk}/related")
            self.assertEqual(response.status_code, 200)
            ranked = [id_by_pk[str(p["item_id"])] for p in response.json()["results"][:5]]
            results.append({"id": key, "auto": sorted(auto), "related_top5": ranked,
                            "classification_status": item.classification_status})
        self.assertEqual(Item.objects.filter(owner=owner).count(), len(items))
        for row in corpus["items"]:
            self.assertEqual(Item.objects.get(pk=items[row["id"]].pk).note, row["text"])
        for field, _, model, _ in groups:
            self.assertEqual(model.objects.filter(owner=owner).count(), len(corpus["taxonomy"][field]))
        predictions = {"schema": 1, "corpus_sha256": corpus_hash(corpus), "items": results}
        anchor = source_anchor_report(corpus, predictions)
        unreviewed = score(corpus, predictions, blank_review(corpus))
        self.assertEqual(unreviewed["status"], "NOT_RUN")
        # Public IDs and taxonomy only. No raw text, database UUIDs, credentials or personal data.
        print("G08_PREDICTIONS_JSON=" + json.dumps(predictions, ensure_ascii=False, sort_keys=True))
        print("G08_SOURCE_ANCHOR_JSON=" + json.dumps(anchor, ensure_ascii=False, sort_keys=True))


class G08DecisionTests(TestCase):
    def setUp(self):
        self.assertEqual(connection.vendor, "postgresql")
        self.owner = get_user_model().objects.create_user(username="g08-decisions")
        self.topic = Topic.objects.create(owner=self.owner, name="Quản lý tài liệu")
        self.tag = Tag.objects.create(owner=self.owner, name="Tài liệu số")
        self.project = Project.objects.create(owner=self.owner, name="Kế hoạch thư viện")

    def item(self, note):
        return Item.objects.create(owner=self.owner, kind=Item.Kind.TEXT, note=note)

    def proposal(self, item, kind, session=None):
        return next(p for p in review(self.owner.pk, item.pk, session)["proposals"]
                    if p["kind"] == kind)

    def test_pinned_auto_and_manual_assignment_survive_reprocessing(self):
        item = self.item("Chủ đề: Quản lý tài liệu\nNhãn: Tài liệu số")
        run_job(item)
        topic_row = ItemTopic.objects.get(item=item, topic=self.topic)
        self.assertEqual(topic_row.origin, Assignment.Origin.AUTO)
        current = next(p for p in review(self.owner.pk, item.pk)["current"] if p["kind"] == "topic")
        pin = decide(self.owner.pk, item.pk, current["receipt"], "pin")
        self.assertEqual(pin["writes"], 1)
        topic_row.refresh_from_db()
        pinned = model_to_dict(topic_row)
        manual = ItemProject.objects.create(item=item, project=self.project)
        manual_before = model_to_dict(manual)
        item.note = "Nội dung đã đổi."
        item.save(update_fields=["note"])
        run_job(item)
        run_job(item)
        self.assertEqual(model_to_dict(ItemTopic.objects.get(pk=topic_row.pk)), pinned)
        self.assertTrue(pinned["user_pinned"])
        self.assertEqual(model_to_dict(ItemProject.objects.get(pk=manual.pk)), manual_before)
        self.assertFalse(ItemTag.objects.filter(item=item, tag=self.tag).exists())

    def test_removed_topic_survives_worker_until_user_restores(self):
        item = self.item("Chủ đề: Quản lý tài liệu")
        run_job(item)
        self.assertEqual(ItemTopic.objects.get(item=item, topic=self.topic).origin, "auto")
        place(self.owner.pk, item.pk, action="remove", folder_id=self.topic.pk,
              expected_version=item.structure_version)
        run_job(item)
        self.assertFalse(ItemTopic.objects.filter(item=item, topic=self.topic).exists())
        self.assertTrue(ItemTopicExclusion.objects.filter(item=item, topic=self.topic).exists())
        self.assertFalse(any(p["kind"] == "topic" for p in review(self.owner.pk, item.pk)["proposals"]))
        place(self.owner.pk, item.pk, action="add", folder_id=self.topic.pk,
              expected_version=item.structure_version)
        run_job(item)
        self.assertTrue(ItemTopic.objects.get(item=item, topic=self.topic).user_pinned)
        self.assertFalse(ItemTopicExclusion.objects.filter(item=item, topic=self.topic).exists())

    def test_accept_undo_pin_undo_and_reject_undo(self):
        item = self.item("Chủ đề: Quản lý tài liệu\nNhãn: Tài liệu số")
        proposal = self.proposal(item, "topic")
        accepted = decide(self.owner.pk, item.pk, proposal["receipt"], "accept")
        self.assertEqual(ItemTopic.objects.get(item=item, topic=self.topic).origin, "user")
        self.assertEqual(undo(self.owner.pk, item.pk, accepted["undo_receipt"])["writes"], 1)
        self.assertFalse(ItemTopic.objects.filter(item=item, topic=self.topic).exists())
        run_job(item)
        current = next(p for p in review(self.owner.pk, item.pk)["current"] if p["kind"] == "topic")
        before = model_to_dict(ItemTopic.objects.get(item=item, topic=self.topic))
        pin = decide(self.owner.pk, item.pk, current["receipt"], "pin")
        self.assertEqual(undo(self.owner.pk, item.pk, pin["undo_receipt"])["writes"], 1)
        self.assertEqual(model_to_dict(ItemTopic.objects.get(item=item, topic=self.topic)), before)
        second = self.item("Nhãn: Tài liệu số")
        session = {}
        tag = self.proposal(second, "tag", session)
        reject = decide(self.owner.pk, second.pk, tag["receipt"], "reject", session)
        self.assertTrue(session[REJECT_SESSION_KEY])
        self.assertFalse(review(self.owner.pk, second.pk, session)["proposals"])
        # Deliberately record current limitation: reject is session scoped, unlike
        # ItemTopicExclusion. A fresh session can propose the same tag.
        self.assertTrue(review(self.owner.pk, second.pk, {})["proposals"])
        self.assertEqual(undo(self.owner.pk, second.pk, reject["undo_receipt"], session)["state"], "undone")
        self.assertTrue(review(self.owner.pk, second.pk, session)["proposals"])
        self.assertFalse(ItemTag.objects.filter(item=second).exists())

    def test_manual_accept_survives_worker_after_text_change(self):
        item = self.item("Nhãn: Tài liệu số")
        proposal = self.proposal(item, "tag")
        decide(self.owner.pk, item.pk, proposal["receipt"], "accept")
        accepted = ItemTag.objects.get(item=item, tag=self.tag)
        self.assertEqual(accepted.origin, Assignment.Origin.USER)
        self.assertFalse(accepted.user_pinned)
        before = model_to_dict(accepted)
        item.note = "Nội dung đã sửa, không còn cụm nhãn cũ."
        item.save(update_fields=["note"])
        run_job(item)
        self.assertEqual(model_to_dict(ItemTag.objects.get(pk=accepted.pk)), before)

    def test_dismissed_related_pair_not_reactivated(self):
        note = "Lưu trữ tài liệu có phiên bản và bằng chứng."
        first, second = self.item(note), self.item(note)
        # Controlled candidate provider isolates pair persistence, not search quality.
        service = OrganizationService(
            candidate_provider=lambda item, texts: [first.pk, second.pk],
            similarity=LexicalSimilarity(min_shared_tokens=6, min_similarity=1.0),
        )
        service.organize(first.pk)
        link = RelatedItem.objects.get(item_a__owner=self.owner)
        link.status = RelatedItem.Status.DISMISSED
        link.save(update_fields=["status"])
        service.organize(first.pk)
        service.organize(second.pk)
        link.refresh_from_db()
        self.assertEqual(link.status, RelatedItem.Status.DISMISSED)
        self.assertEqual(RelatedItem.objects.filter(item_a__owner=self.owner).count(), 1)
        self.assertEqual(Item.objects.filter(owner=self.owner).count(), 2)
