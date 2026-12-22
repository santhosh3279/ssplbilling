import frappe
from frappe.tests import IntegrationTestCase

from ssplbilling.desk_access import is_desk_blocked


class TestDeskAccess(IntegrationTestCase):
	def make_user(self, *roles):
		return frappe.get_doc(
			{
				"doctype": "User",
				"email": f"desk-{frappe.generate_hash(length=8)}@example.com",
				"first_name": "Desk Test",
				"send_welcome_email": 0,
				"roles": [{"role": role} for role in roles],
			}
		).insert(ignore_permissions=True).name

	def make_access(self, block, user=None, group_user=None, enabled=1):
		doc = {
			"doctype": "SSPL Dashboard Tile Access",
			"applies_to": "User",
			"user": user,
			"enabled": enabled,
			"block_desk": block,
			"tiles": [{"tile": frappe.db.get_value("SSPL Dashboard Tile", {}, "name")}],
		}
		if group_user:
			group = frappe.get_doc(
				{
					"doctype": "User Group",
					"name": f"desk-{frappe.generate_hash(length=8)}",
					"user_group_members": [{"user": group_user}],
				}
			).insert(ignore_permissions=True)
			doc.update({"applies_to": "User Group", "user_group": group.name})
		return frappe.get_doc(doc).insert(ignore_permissions=True)

	def test_user_record(self):
		user = self.make_user("Sales User")
		self.assertFalse(is_desk_blocked(user))
		access = self.make_access(1, user=user)
		self.assertTrue(is_desk_blocked(user))
		access.block_desk = 0
		access.save(ignore_permissions=True)
		self.assertFalse(is_desk_blocked(user))

	def test_disabled_record_is_ignored(self):
		user = self.make_user("Sales User")
		self.make_access(1, user=user, enabled=0)
		self.assertFalse(is_desk_blocked(user))

	def test_group_records(self):
		user = self.make_user("Sales User")
		self.make_access(1, group_user=user)
		self.assertTrue(is_desk_blocked(user))
		self.make_access(0, group_user=user)
		self.assertFalse(is_desk_blocked(user))
		self.make_access(1, user=user)
		self.assertTrue(is_desk_blocked(user))

	def test_only_administrator_is_exempt(self):
		user = self.make_user("System Manager")
		self.make_access(1, user=user)
		self.assertTrue(is_desk_blocked(user))
		self.assertFalse(is_desk_blocked("Administrator"))
