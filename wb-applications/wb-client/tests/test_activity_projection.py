"""Independent client rejects malformed or disclosure-widening activity pages."""
import unittest
from wb_client.activity import validate_page
from wb_client.errors import ClientError


class ActivityProjection(unittest.TestCase):
    def setUp(self):
        self.handle = "a"*64
        self.row = dict(seq=1, revision=1, item="1"*32, kind="commentary",
                        state="completed", text="Checking the plot.")
        self.page = dict(request_handle=self.handle, items=[self.row], coverage="live",
                         next="1."+"0"*32+"."+"a"*32, more=False, sealed=False, reason=None)

    def test_closed_public_fields_and_request_bound(self):
        self.assertEqual(validate_page(self.page, self.handle), self.page)
        for changes in (dict(request_handle="b"*64), dict(items=[{**self.row, "args":{}}]),
                        dict(items=[self.row, self.row]), dict(items=[{**self.row, "kind":"reasoning"}]),
                        dict(items=[{**self.row, "text":"x"*2049}]), dict(coverage="pending_turn"),
                        dict(reason="raw command text"), dict(next="native-thread-id")):
            with self.subTest(changes=list(changes)), self.assertRaises(ClientError):
                validate_page({**self.page, **changes}, self.handle)
