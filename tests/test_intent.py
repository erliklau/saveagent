import unittest

from intent import Plan, command, plan_batch, preview_reply

BOT = "999"
HANDLE = "SaveAgent"


def post(request="1", author="10", text="@SaveAgent save video", target="500", **extra):
    return {"id": request, "author_id": author, "text": text,
            "referenced_posts": ([{"type": "replied_to", "id": target}] if target else []),
            **extra}


def target_response(**changes):
    data = {"id": "500", "author_id": "20", "possibly_sensitive": False}
    data.update(changes)
    return {"data": data, "includes": {"users": [{"id": "20", "protected": False}]}}


class IntentTests(unittest.TestCase):
    def test_english(self):
        for text in ("@saveagent SAVE VIDEO", "@SaveAgent save this!", "@SaveAgent download video"):
            self.assertEqual(command(text, HANDLE), ("save", "en"))

    def test_chinese(self):
        self.assertEqual(command("@SaveAgent保存视频。", HANDLE), ("save", "zh"))
        self.assertEqual(command("@SaveAgent 下载视频", HANDLE), ("save", "zh"))

    def test_non_requests(self):
        for text in ("I like @SaveAgent", "@SaveAgent", "@SaveAgent do not save",
                     "@SaveAgent save this later maybe", "@SaveAgentFake save video",
                     '"@SaveAgent save video"', "@SaveAgent save video @another",
                     "@SaveAgent save video https://example.invalid/"):
            self.assertIsNone(command(text, HANDLE), text)

    def test_explicit_reply_target(self):
        self.assertEqual(plan_batch([post()], HANDLE, BOT),
                         [Plan("1", "lookup_required", "en", "500")])

    def test_legacy_reference_shape(self):
        p = post()
        p["referenced_tweets"] = p.pop("referenced_posts")
        self.assertEqual(plan_batch([p], HANDLE, BOT)[0].target_id, "500")

    def test_no_target_and_quote(self):
        p = post(target=None, referenced_posts=[{"type": "quoted", "id": "500"}])
        plan = plan_batch([p], HANDLE, BOT)[0]
        self.assertEqual(plan.action, "no_target")
        self.assertIn("original", preview_reply(plan))

    def test_ambiguous_and_invalid_target(self):
        for refs in ([{"type": "replied_to", "id": "500"}, {"type": "replied_to", "id": "501"}],
                     [{"type": "replied_to", "id": "https://bad.invalid"}],
                     [{"type": "replied_to", "id": "1"}]):
            self.assertEqual(plan_batch([post(referenced_posts=refs)], HANDLE, BOT)[0].action,
                             "no_target")

    def test_duplicate_and_self_ignore(self):
        self.assertEqual(len(plan_batch([post(), post(), post("2", BOT)], HANDLE, BOT)), 1)
        self.assertEqual(plan_batch([post()], HANDLE, BOT, previously_seen={"1"}), [])

    def test_stop_precedes_save_in_batch(self):
        p = [post("1"), post("2", text="@SaveAgent stop"), post("3", author="11")]
        plans = plan_batch(p, HANDLE, BOT)
        self.assertEqual([(p.request_id, p.action) for p in plans],
                         [("2", "opt_out"), ("3", "lookup_required")])
        self.assertIsNone(preview_reply(plans[0]))

    def test_stop_honored_even_if_flagged_sensitive(self):
        p = [post("1"), post("2", text="@SaveAgent stop", possibly_sensitive=True)]
        self.assertEqual([(p.request_id, p.action) for p in plan_batch(p, HANDLE, BOT)],
                         [("2", "opt_out")])

    def test_preexisting_opt_out(self):
        self.assertEqual(plan_batch([post()], HANDLE, BOT, opted_out={"10"}), [])

    def test_missing_author_and_sensitive_request(self):
        self.assertEqual(plan_batch([post(author=None), post("2", possibly_sensitive=True),
                                     post("3", withheld={"copyright": True})], HANDLE, BOT), [])

    def test_no_link_without_real_lookup(self):
        plan = plan_batch([post()], HANDLE, BOT)[0]
        self.assertIsNone(preview_reply(plan))
        self.assertIsNone(preview_reply(plan, {"errors": [{"title": "Not found"}]}))

    def test_preview_public_original_only(self):
        plan = plan_batch([post()], HANDLE, BOT)[0]
        out = preview_reply(plan, target_response())
        self.assertIn("https://x.com/i/status/500", out)
        self.assertNotIn("downloaded", out)

    def test_restricted_unknown_and_mismatched_target_fail_closed(self):
        plan = plan_batch([post()], HANDLE, BOT)[0]
        protected = target_response()
        protected["includes"]["users"][0]["protected"] = True
        missing = target_response()
        missing["includes"] = {}
        for payload in (protected, missing, target_response(possibly_sensitive=True),
                        target_response(possibly_sensitive=None),
                        target_response(withheld={"copyright": True}),
                        target_response(scopes={"followers": True}),
                        target_response(id="501")):
            self.assertIsNone(preview_reply(plan, payload))

    def test_stop_does_not_reply(self):
        self.assertEqual(command("@SaveAgent 取消订阅", HANDLE), ("stop", "zh"))
        self.assertIsNone(preview_reply(Plan("1", "opt_out", "zh")))


if __name__ == "__main__":
    unittest.main()
