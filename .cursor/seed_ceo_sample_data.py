"""Site sample data so the CEO Command Center workbook can open.

Nothing here is an app fixture, and this file stores no passwords.
"""

from __future__ import annotations

import json
import os

import frappe

SITE = "ceo.localhost"
SITES = "/home/ubuntu/frappe-bench/sites"
COMPANY = "Biztek"
ABBR = "BZ"


def main() -> None:
	os.chdir("/home/ubuntu/frappe-bench")
	frappe.init(site=SITE, sites_path=SITES)
	frappe.connect()
	frappe.set_user("Administrator")
	frappe.flags.mute_emails = True
	try:
		complete_setup()
		ensure_pdc_fields()
		grant_insights_roles()
		seed_operations()
		import_ceo_workbook()
		frappe.db.commit()
	finally:
		frappe.destroy()


def complete_setup() -> None:
	if frappe.db.exists("Company", COMPANY):
		return
	from frappe.desk.page.setup_wizard.setup_wizard import setup_complete

	setup_complete(
		{
			"language": "English",
			"country": "United States",
			"timezone": "America/New_York",
			"currency": "USD",
			"company_name": COMPANY,
			"company_abbr": ABBR,
			"chart_of_accounts": "Standard",
			"fy_start_date": "2026-01-01",
			"fy_end_date": "2026-12-31",
			"domain": "Services",
			"enable_telemetry": 0,
		}
	)
	frappe.db.commit()


def ensure_pdc_fields() -> None:
	"""The CEO PDC query filters Payment Entry custom fields this app does not ship."""
	specs = [
		{
			"fieldname": "custom_pdc_payment",
			"label": "PDC Payment",
			"fieldtype": "Check",
			"insert_after": "reference_no",
		},
		{
			"fieldname": "custom_pdc_status",
			"label": "PDC Status",
			"fieldtype": "Select",
			"options": "\nPending\nCleared",
			"insert_after": "custom_pdc_payment",
		},
	]
	for spec in specs:
		name = f"Payment Entry-{spec['fieldname']}"
		if frappe.db.exists("Custom Field", name):
			continue
		frappe.get_doc(
			{
				"doctype": "Custom Field",
				"dt": "Payment Entry",
				"module": "Accounts",
				**spec,
			}
		).insert(ignore_permissions=True)
	frappe.clear_cache(doctype="Payment Entry")


def grant_insights_roles() -> None:
	user = frappe.get_doc("User", "Administrator")
	for role in ("Insights Admin", "Insights User"):
		if frappe.db.exists("Role", role) and role not in frappe.get_roles("Administrator"):
			user.add_roles(role)


def ensure_bank() -> str:
	name = frappe.db.get_value(
		"Account",
		{"company": COMPANY, "account_type": "Bank", "is_group": 0},
		"name",
	)
	if name:
		return name
	parent = frappe.db.get_value(
		"Account",
		{"company": COMPANY, "account_name": "Bank Accounts", "is_group": 1},
		"name",
	)
	doc = frappe.get_doc(
		{
			"doctype": "Account",
			"account_name": "Business Checking",
			"parent_account": parent,
			"is_group": 0,
			"company": COMPANY,
			"account_type": "Bank",
		}
	).insert(ignore_permissions=True)
	frappe.db.set_value("Company", COMPANY, "default_bank_account", doc.name)
	return doc.name


def account(account_name: str) -> str:
	name = frappe.db.get_value(
		"Account",
		{"account_name": account_name, "company": COMPANY, "is_group": 0},
		"name",
	)
	if not name:
		frappe.throw(f"Missing account {account_name} for {COMPANY}")
	return name


def warehouse() -> str:
	name = frappe.db.get_value(
		"Warehouse",
		{"company": COMPANY, "is_group": 0},
		"name",
		order_by="creation asc",
	)
	if not name:
		frappe.throw(f"Missing warehouse for {COMPANY}")
	return name


def seed_operations() -> None:
	if frappe.db.exists("Customer", "Northwind Traders"):
		return

	wh = warehouse()
	income = account("Sales")
	cash = account("Cash")
	bank = ensure_bank()
	receivable = frappe.db.get_value("Company", COMPANY, "default_receivable_account")
	payable = frappe.db.get_value("Company", COMPANY, "default_payable_account")
	cost_center = frappe.db.get_value("Company", COMPANY, "cost_center")

	root_dept = frappe.db.get_value("Department", {"is_group": 1}, "name")
	for dept in ("Sales", "Operations"):
		if not frappe.db.exists("Department", {"department_name": dept, "company": COMPANY}):
			frappe.get_doc(
				{
					"doctype": "Department",
					"department_name": dept,
					"company": COMPANY,
					"parent_department": root_dept,
					"is_group": 0,
				}
			).insert(ignore_permissions=True)

	item = frappe.get_doc(
		{
			"doctype": "Item",
			"item_code": "CEO-WIDGET",
			"item_name": "CEO Widget",
			"item_group": "Products",
			"stock_uom": "Nos",
			"is_stock_item": 1,
			"standard_rate": 250,
		}
	).insert(ignore_permissions=True)

	customer = frappe.get_doc(
		{
			"doctype": "Customer",
			"customer_name": "Northwind Traders",
			"customer_type": "Company",
			"customer_group": "Commercial",
			"territory": "United States",
		}
	).insert(ignore_permissions=True)

	supplier = frappe.get_doc(
		{
			"doctype": "Supplier",
			"supplier_name": "Harbor Supplies",
			"supplier_group": "Services",
			"country": "United States",
		}
	).insert(ignore_permissions=True)

	frappe.get_doc(
		{
			"doctype": "Stock Entry",
			"stock_entry_type": "Material Receipt",
			"purpose": "Material Receipt",
			"company": COMPANY,
			"posting_date": "2026-06-15",
			"items": [
				{
					"item_code": item.name,
					"qty": 40,
					"basic_rate": 80,
					"t_warehouse": wh,
					"cost_center": cost_center,
				}
			],
		}
	).insert(ignore_permissions=True).submit()

	so = frappe.get_doc(
		{
			"doctype": "Sales Order",
			"customer": customer.name,
			"company": COMPANY,
			"transaction_date": "2026-11-01",
			"delivery_date": "2026-12-20",
			"items": [
				{
					"item_code": item.name,
					"qty": 5,
					"rate": 400,
					"warehouse": wh,
				}
			],
		}
	).insert(ignore_permissions=True)
	so.submit()

	def sales_invoice(posting_date: str, due_date: str, qty: int) -> frappe.Document:
		doc = frappe.get_doc(
			{
				"doctype": "Sales Invoice",
				"customer": customer.name,
				"company": COMPANY,
				"posting_date": posting_date,
				"due_date": due_date,
				"set_posting_time": 1,
				"items": [
					{
						"item_code": item.name,
						"qty": qty,
						"rate": 400,
						"warehouse": wh,
						"income_account": income,
						"cost_center": cost_center,
					}
				],
				"debit_to": receivable,
			}
		).insert(ignore_permissions=True)
		doc.submit()
		return doc

	open_invoice = sales_invoice("2026-09-01", "2026-09-15", 3)
	paid_invoice = sales_invoice("2026-11-20", "2026-12-20", 2)

	frappe.get_doc(
		{
			"doctype": "Purchase Invoice",
			"supplier": supplier.name,
			"company": COMPANY,
			"posting_date": "2026-10-05",
			"due_date": "2026-11-05",
			"set_posting_time": 1,
			"bill_no": "HS-1001",
			"items": [
				{
					"item_code": item.name,
					"qty": 4,
					"rate": 90,
					"warehouse": wh,
					"expense_account": account("Cost of Goods Sold"),
					"cost_center": cost_center,
				}
			],
			"credit_to": payable,
		}
	).insert(ignore_permissions=True).submit()

	receive = frappe.get_doc(
		{
			"doctype": "Payment Entry",
			"payment_type": "Receive",
			"party_type": "Customer",
			"party": customer.name,
			"company": COMPANY,
			"posting_date": "2026-11-25",
			"mode_of_payment": "Wire Transfer",
			"paid_from": receivable,
			"paid_to": bank,
			"paid_amount": paid_invoice.grand_total,
			"received_amount": paid_invoice.grand_total,
			"reference_no": "RCPT-1",
			"reference_date": "2026-11-25",
			"references": [
				{
					"reference_doctype": "Sales Invoice",
					"reference_name": paid_invoice.name,
					"allocated_amount": paid_invoice.grand_total,
				}
			],
		}
	).insert(ignore_permissions=True)
	receive.submit()

	pdc = frappe.get_doc(
		{
			"doctype": "Payment Entry",
			"payment_type": "Pay",
			"party_type": "Supplier",
			"party": supplier.name,
			"company": COMPANY,
			"posting_date": "2026-12-01",
			"mode_of_payment": "Check",
			"paid_from": bank,
			"paid_to": payable,
			"paid_amount": 150,
			"received_amount": 150,
			"reference_no": "PDC-4401",
			"reference_date": "2026-12-28",
			"custom_pdc_payment": 1,
			"custom_pdc_status": "Pending",
		}
	).insert(ignore_permissions=True)
	pdc.submit()

	# A small cash receipt so Cash in Hand is not only the opening equity.
	frappe.get_doc(
		{
			"doctype": "Payment Entry",
			"payment_type": "Receive",
			"party_type": "Customer",
			"party": customer.name,
			"company": COMPANY,
			"posting_date": "2026-08-10",
			"mode_of_payment": "Cash",
			"paid_from": receivable,
			"paid_to": cash,
			"paid_amount": 75,
			"received_amount": 75,
			"reference_no": "CASH-1",
			"reference_date": "2026-08-10",
		}
	).insert(ignore_permissions=True).submit()

	stage = frappe.db.get_value("Sales Stage", {}, "name") or "Prospecting"
	frappe.get_doc(
		{
			"doctype": "Opportunity",
			"opportunity_from": "Customer",
			"party_name": customer.name,
			"customer_name": customer.customer_name,
			"opportunity_type": "Sales",
			"sales_stage": stage,
			"status": "Open",
			"company": COMPANY,
			"transaction_date": "2026-11-10",
			"expected_closing": "2026-12-31",
			"opportunity_amount": 12000,
			"conversion_rate": 1,
		}
	).insert(ignore_permissions=True)

	for first, dept in (("Amina", "Sales"), ("Luis", "Operations")):
		dept_name = frappe.db.get_value(
			"Department", {"department_name": dept, "company": COMPANY}, "name"
		)
		frappe.get_doc(
			{
				"doctype": "Employee",
				"first_name": first,
				"gender": "Female" if first == "Amina" else "Male",
				"date_of_birth": "1992-04-12",
				"date_of_joining": "2024-03-01",
				"status": "Active",
				"company": COMPANY,
				"department": dept_name,
			}
		).insert(ignore_permissions=True)

	# Keep the open invoice outstanding so AR charts have a row.
	assert frappe.db.get_value("Sales Invoice", open_invoice.name, "outstanding_amount") > 0


def import_ceo_workbook() -> None:
	if frappe.db.exists("Insights Workbook", {"title": "CEO Command Center"}):
		return
	path = os.path.join(
		frappe.get_app_path("biztek_ceo_insights"),
		"workbook_templates",
		"ceo",
		"workbook.json",
	)
	with open(path) as handle:
		payload = json.load(handle)
	from insights.insights.doctype.insights_workbook.insights_workbook import import_workbook

	result = import_workbook(payload)
	print(f"Imported CEO workbook {result['workbook']}")


if __name__ == "__main__":
	main()
