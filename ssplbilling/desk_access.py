"""Keeps users with "Block ERPNext Desk" ticked in SSPL Dashboard Tile Access out of Desk.

Screen block only: /api stays open because the billing app needs it, so role permissions
remain the data protection.
"""

import frappe
from werkzeug.exceptions import HTTPException
from werkzeug.utils import redirect

from ssplbilling.api.dashboard_api import get_tile_access_names

DESK_ROOTS = ("desk", "app", "apps")
BILLING_APP = "/frontend"


def is_desk_blocked(user):
	# System Managers are not exempt: the counter users hold that role. Administrator can
	# always get in to untick the box.
	if user in ("Guest", "Administrator"):
		return False
	names = get_tile_access_names(user)
	# Like the other flags, the most permissive group record wins
	return bool(names) and all(
		frappe.get_cached_doc("SSPL Dashboard Tile Access", name).get("block_desk") for name in names
	)


def _redirect_to_billing():
	# 302 + no-store: a cached redirect would keep the user out after the box is unticked
	response = redirect(BILLING_APP, code=302)
	response.headers["Cache-Control"] = "no-store"
	return response


def block_desk_request():
	"""before_request hook. Frappe renders /desk before looking at page_renderer hooks."""
	root = frappe.request.path.strip("/ ").split("/", 1)[0]
	if root in DESK_ROOTS and is_desk_blocked(frappe.session.user):
		raise HTTPException(response=_redirect_to_billing())


class BlockedDeskPage:
	"""page_renderer hook for other ways to reach Desk: / as home page, /desk.html."""

	def __init__(self, path, http_status_code=None):
		self.path = path

	def can_render(self):
		return self.path in DESK_ROOTS and is_desk_blocked(frappe.session.user)

	def render(self):
		return _redirect_to_billing()
