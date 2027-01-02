from datetime import datetime
from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase
from frappe.utils import add_days, getdate

from ssplbilling.api import due_reminder_api as dr
from ssplbilling.api import whatsapp_api as wa

MODULE = "ssplbilling.api.due_reminder_api"


class TestDueReminder(UnitTestCase):
	"""Customers, balances and the gateway are stand-ins: nothing is written or sent."""

	def setUp(self):
		self.today = getdate()
		self.customers = {}
		self.sent, self.results, self.companies = [], [], []
		self.config = frappe._dict(enabled=True, time=datetime(2000, 1, 1, 0, 0).time(), session="s1")
		self.failures = {}
		self.ready = True

		def due(today, customer=None):
			return [
				n
				for n, c in self.customers.items()
				if c.due == today and not c.off and c.sent_for != today and customer in (None, n)
			]

		def message(party_type, party, as_on_date=None, company=None):
			self.companies.append(company)
			c = self.customers[party]
			return {"text": "hi", "phone": c.phone, "enabled": c.whatsapp}

		def send(party_type, party, number, text, row, is_saved=True, on_error=None):
			if error := self.failures.get(party):
				on_error(error)
				raise frappe.ValidationError(str(error))
			self.sent.append(party)

		def ready_row():
			if not self.ready:
				raise frappe.ValidationError("not connected")
			return frappe._dict(session_name="s1")

		for target, new in {
			f"{MODULE}._config": lambda: self.config,
			f"{MODULE}._main_company": lambda: "Main",
			f"{MODULE}._due_customers": due,
			f"{MODULE}._owes": lambda c: self.customers[c].balance > dr.SETTLED_BELOW,
			f"{MODULE}._mark": lambda c, d: self.customers[c].update(sent_for=d),
			f"{MODULE}._save_result": lambda text, waiting=False: self.results.append(text),
			f"{MODULE}._ready_row": ready_row,
			f"{MODULE}.SECONDS_BETWEEN_SENDS": 0,
			"ssplbilling.api.whatsapp_api._outstanding_message": message,
			"ssplbilling.api.whatsapp_api._send_outstanding_text": send,
		}.items():
			p = patch(target, new)
			p.start()
			self.addCleanup(p.stop)
		for method in ("commit", "rollback"):
			p = patch.object(frappe.db, method)
			p.start()
			self.addCleanup(p.stop)

	def add(self, name, **values):
		self.customers[name] = frappe._dict(
			{
				"due": self.today,
				"off": 0,
				"sent_for": None,
				"balance": 100,
				"phone": "919999999999",
				"whatsapp": True,
			}
			| values
		)

	def test_sent_once_per_due_date(self):
		self.add("A")
		dr.send_due_reminders()
		dr.send_due_reminders()
		self.assertEqual(self.sent, ["A"])
		self.customers["A"].sent_for = add_days(self.today, -7)
		dr.send_due_reminders()
		self.assertEqual(self.sent, ["A", "A"])

	def test_message_covers_main_company_only(self):
		self.add("A")
		dr.send_due_reminders()
		self.assertEqual(self.companies, ["Main"])

	def test_who_is_left_out(self):
		self.add("overdue", due=add_days(self.today, -1))
		self.add("opted out", off=1)
		self.add("in credit", balance=-50)
		self.add("no number", phone="")
		self.add("whatsapp off", whatsapp=False)
		dr.send_due_reminders()
		self.assertEqual(self.sent, [])

	def test_switched_off_or_too_early(self):
		self.add("A")
		self.config.enabled = False
		with patch.object(frappe, "enqueue") as enqueue:
			dr.run_due_reminders()
			dr.send_due_reminders()
			self.config.enabled = True
			self.config.time = datetime(2000, 1, 1, 10, 0).time()
			with patch(f"{MODULE}.now_datetime", lambda: datetime(2027, 1, 1, 9, 59)):
				dr.run_due_reminders()
			enqueue.assert_not_called()
			with patch(f"{MODULE}.now_datetime", lambda: datetime(2027, 1, 1, 10, 0)):
				dr.run_due_reminders()
			enqueue.assert_called_once()
		self.assertEqual(self.sent, [])

	def test_session_down_marks_nobody(self):
		self.add("A")
		self.ready = False
		dr.send_due_reminders()
		self.assertIsNone(self.customers["A"].sent_for)
		self.ready = True
		dr.send_due_reminders()
		self.assertEqual(self.sent, ["A"])

	def test_failed_sends(self):
		cases = {
			"bad number": (wa.OpenWAError(400, "invalid chat"), False, True),
			"busy": (wa.OpenWAError(429, "busy", wa.RATE_LIMIT_CODE), True, False),
			"unreachable": (wa.OpenWAError(0, "cannot reach"), True, False),
			"timeout": (wa.OpenWAError(0, "slow", wa.TIMEOUT_CODE), False, False),
		}
		for label, (error, retried, goes_on) in cases.items():
			with self.subTest(label):
				self.customers, self.sent = {}, []
				self.add("A")
				self.add("B")
				self.failures = {"A": error}
				dr.send_due_reminders()
				self.assertEqual(self.customers["A"].sent_for is None, retried)
				self.assertEqual(self.sent, ["B"] if goes_on else [])


class TestOwes(UnitTestCase):
	def test_balance_is_main_company_only(self):
		with (
			patch(f"{MODULE}._main_company", lambda: "Main"),
			patch.object(frappe, "get_all", return_value=[(100, 40)]) as get_all,
		):
			self.assertTrue(dr._owes("A"))
		self.assertEqual(get_all.call_args.kwargs["filters"]["company"], "Main")
