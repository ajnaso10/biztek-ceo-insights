# CEO Dashboard inventory

Source of truth: the Insights workbook template at `biztek_ceo_insights/workbook_templates/ceo/` (`manifest.json` version 7, workbook `template-ceo-command-center`). The desk Insights workspace only links to `/insights/dashboards`. Cards do not navigate anywhere yet (manifest note: card-to-detail is not wired).

This is an inventory for a later native Frappe page. It does not change the workbook.

## Workbook

| | |
| --- | --- |
| Title | CEO Command Center |
| Template folder | `workbook_templates/ceo` |
| Required app | `erpnext` |
| Data source | Insights `Site DB` (the site's MariaDB), live connection |
| Grid | Insights 20-column grid |

Every dashboard in the workbook has two filters. Neither filter item sets `column`, so they are not bound to a query column:

| Filter | Type | Default |
| --- | --- | --- |
| Date Range | Date, operator `within` | Last 12 months |
| Company | String, operator `=` | empty (all companies) |

Queries that can take those filters expose `company` and a date column listed below. Two cases should not get a naive date-range filter:

- **Cash in Hand, Cash in Bank, Net Cash** sum every non-cancelled cash/bank GL entry. A posting-date window would turn the balance into a period movement. A native page should keep them as balances (as-of the range end, or all time, matching this workbook).
- **Headcount, HR KPI, Headcount by Department** count active employees. The query has no date column. Payroll uses salary slip `end_date`.

## Queries

| Query | Title | Reads | Filters in the query | Derived fields |
| --- | --- | --- | --- | --- |
| `tq-gl-pl` | P/L GL Entries | `GL Entry` inner join `Account` (report type Profit and Loss), left join `Company` | `is_cancelled = 0`, voucher type is not Period Closing Voucher | `sales_amount` = income credit − debit; `direct_cost` = COGS and Direct Expense debit − credit; `operating_cost` = other expense debit − credit. Date: `posting_date`. |
| `tq-sales-invoices` | Sales Invoices | `Sales Invoice` left join `Company` | `docstatus = 1` | Date: `posting_date`. Amount used by charts: `base_net_total`. |
| `tq-sales-orders` | Sales Orders | `Sales Order` left join `Company` | `docstatus = 1` | `pending_value` = `base_grand_total − advance_paid`. `is_pending` = status in To Deliver and Bill, To Bill, To Deliver, To Pay. Date: `transaction_date`. |
| `tq-ar` | AR Open Invoices | `Payment Ledger Entry` summarized by `against_voucher_no`, inner join `Sales Invoice`, left join `Company` | delinked = 0, party type Customer, against voucher type Sales Invoice, then outstanding > 0.5 | `days_overdue` from `due_date`. Buckets: Not Due, 1–30, 31–60, 61–90, 90+. `overdue_outstanding` if days > 0. `over60_outstanding` if days > 60. |
| `tq-ap` | AP Open Invoices | `Payment Ledger Entry` summarized by voucher, inner join `Purchase Invoice`, left join `Company` | delinked = 0, party type Supplier, against voucher type Purchase Invoice, outstanding > 0.5 | `days_overdue` from `due_date` (same buckets). Charts use `outstanding` only. |
| `tq-cashflow` | Payments Cash Flow | `Payment Entry` left join `Company` | `docstatus = 1`, payment type Receive or Pay | `inflow` / `outflow` / `net_amount` from `base_received_amount` and `base_paid_amount`. Date: `posting_date`. |
| `tq-cash-bank-gl` | Cash and Bank GL | `GL Entry` inner join `Account` | `is_cancelled = 0`, account is not a group, account type Cash or Bank | `balance` = debit − credit. Date column exists (`posting_date`) but the cards sum all rows. |
| `tq-stock-bins` | Stock Balances | `Bin` left join `Company`, inner join `Item` | none | `actual_qty`, `stock_value`, warehouse, item. No date. |
| `tq-stock-movements` | Stock Movements | `Stock Ledger Entry` left join `Company` | `is_cancelled = 0` | `incoming_value` / `outgoing_value` from `stock_value_difference` and the sign of `actual_qty`. Date: `posting_date`. |
| `tq-opportunities` | Opportunities | `Opportunity` left join `Company` | none in the query; open-pipeline charts add `status = Open` | `sales_stage`, `base_opportunity_amount`. Date: `transaction_date`. |
| `tq-employees` | Employees | `Employee` | `status = Active` | `department`. No date. |
| `tq-salary-slips` | Salary Slips | `Salary Slip` left join `Company` | `docstatus = 1` | Amount: `base_gross_pay`. Date: `end_date`. Salary Slip is an HRMS doctype. |
| `tq-pdc-payable` | PDC Pending Payable | `Payment Entry` left join `Company` | `docstatus = 1`, payment type Pay, `custom_pdc_payment = 1`, `custom_pdc_status = Pending` | Amount: `base_paid_amount`. Cheque fields: `reference_no`, `reference_date`, `party`. These two custom fields are not shipped by this app. |

## CEO Command Center

Layout is `y`, then `x`, on the 20-column grid. Number cards in the first rows are `w=4 h=4` (five across), then `w=5`, then charts at `w=10 h=14`.

| Card / chart | Type | Query | What it shows | Natural link |
| --- | --- | --- | --- | --- |
| Date Range | filter | — | Default Last 12 months, unbound | Bind per query date column above. Do not apply it to cash balances or headcount. |
| Company | filter | — | Unbound | `company =` on every query that has `company`. |
| Pending Sales Orders Value | Number | `tq-sales-orders` | `sum(pending_value)` where `is_pending = 1` | Sales Order list: submitted, status in To Deliver and Bill, To Bill, To Deliver, To Pay. Report: Sales Order Analysis. Detail board: Pending Sales Orders. |
| Total Sales Orders | Number | `tq-sales-orders` | `count(name)` of submitted orders | Sales Order list, submitted. Report: Sales Order Analysis. Detail board: Total Sales Orders. |
| Total Stock Value | Number | `tq-stock-bins` | `sum(stock_value)` | Report: Stock Balance. Detail board: Total Stock. |
| Total AR | Number | `tq-ar` | `sum(outstanding)` of open customer invoices | Report: Accounts Receivable. Detail board: Total A/R. |
| Total AP | Number | `tq-ap` | `sum(outstanding)` of open supplier invoices | Report: Accounts Payable. Detail board: Total A/P. |
| PDC Pending Payable | Number | `tq-pdc-payable` | `sum(base_paid_amount)` | Payment Entry list: Pay, submitted, `custom_pdc_payment = 1`, `custom_pdc_status = Pending`. No standard report. Detail board: PDC Pending Payable. |
| Cash in Hand | Number | `tq-cash-bank-gl` | `sum(balance)` where account type is Cash | Report: General Ledger, accounts of type Cash (all postings, not a period slice). Detail board: Cash in Hand. |
| Net Cash | Number | `tq-cash-bank-gl` | `sum(balance)` for Cash and Bank | Report: General Ledger for Cash and Bank accounts, or Trial Balance for those accounts. Detail board: Net Cash. |
| Cash in Bank | Number | `tq-cash-bank-gl` | `sum(balance)` where account type is Bank | Report: General Ledger, accounts of type Bank. Detail board: Cash in Bank. |
| Headcount and Payroll | Number | `tq-employees` | `count(name)` of active employees (title mentions payroll; the measure is headcount only) | Employee list, status Active. Detail board: Total Head Count. |
| Payroll Cost | Number | `tq-salary-slips` | `sum(base_gross_pay)`, monthly window on `end_date` | Salary Slip list, submitted. Report: Salary Register. Detail board: Salary Total. |
| HR KPI | Number | `tq-employees` | `count(name)` of active employees (same measure as Headcount) | Employee list, status Active. Detail board: HR KPI. |
| Sales | Number | `tq-gl-pl` | `sum(sales_amount)` | Report: Profit and Loss Statement. |
| Direct Costs | Number | `tq-gl-pl` | `sum(direct_cost)` | Report: Profit and Loss Statement. |
| Gross Profit | Number | `tq-gl-pl` | `sum(sales_amount) − sum(direct_cost)` | Report: Profit and Loss Statement. |
| Operating Costs | Number | `tq-gl-pl` | `sum(operating_cost)` | Report: Profit and Loss Statement. |
| Net Profit | Number | `tq-gl-pl` | sales − direct costs − operating costs | Report: Profit and Loss Statement. |
| Net Revenue | Number | `tq-sales-invoices` | `sum(base_net_total)`, monthly window on `posting_date` | Sales Invoice list, submitted. Report: Sales Analytics. |
| Gross Profit Margin | Number | `tq-gl-pl` | `(sales − direct costs) / sales × 100`, 1 decimal, suffix `%` | Report: Profit and Loss Statement. |
| AR Overdue > 60 Days | Number | `tq-ar` | `sum(over60_outstanding)` | Report: Accounts Receivable, range over 60 days. |
| AR Overdue % | Number | `tq-ar` | overdue outstanding / total outstanding × 100 | Report: Accounts Receivable. |
| Inflows | Number | `tq-cashflow` | `sum(inflow)` | Payment Entry list, type Receive, submitted. Report: Cash Flow. |
| Outflows | Number | `tq-cashflow` | `sum(outflow)` | Payment Entry list, type Pay, submitted. Report: Cash Flow. |
| Net Cash Flow | Number | `tq-cashflow` | `sum(net_amount)` | Report: Cash Flow. Detail board: Net Cash. |
| Stock SKUs | Number | `tq-stock-bins` | `count_distinct(item_code)` | Report: Stock Balance. Detail board: Total Stock. |
| P/L Components, per Month | Bar | `tq-gl-pl` | Sales, Direct Costs, Operating Costs by `posting_date` month | Report: Profit and Loss Statement, periodicity monthly. |
| Inflows vs Outflows, per Month | Line | `tq-cashflow` | Inflows, Outflows, and Net by `posting_date` month | Report: Cash Flow, periodicity monthly. |
| Net Revenue, per Month | Line | `tq-sales-invoices` | `sum(base_net_total)` by `posting_date` month | Report: Sales Analytics, periodicity monthly. |
| AR Ageing | Bar | `tq-ar` | `sum(outstanding)` by ageing bucket | Report: Accounts Receivable (ageing). Detail board: Total A/R. |
| Stock Value by Warehouse | Bar | `tq-stock-bins` | `sum(stock_value)` by warehouse | Report: Stock Balance, group by warehouse. |
| Stock In vs Out Value, per Month | Bar | `tq-stock-movements` | Incoming and outgoing value by `posting_date` month | Report: Stock Ledger. |
| Open Opportunities | Number | `tq-opportunities` | `count(name)` where status is Open | Opportunity list, status Open. Report: Sales Funnel. |
| Pipeline Value | Number | `tq-opportunities` | `sum(base_opportunity_amount)` where status is Open | Opportunity list, status Open. Report: Sales Funnel. |
| Pipeline Value by Sales Stage | Funnel | `tq-opportunities` | `sum(base_opportunity_amount)` by `sales_stage`, status Open | Opportunity list, status Open. Report: Sales Funnel. |
| Open Pipeline Value, per Month | Bar | `tq-opportunities` | `sum(base_opportunity_amount)` by `transaction_date` month, status Open | Opportunity list, status Open. Report: Sales Funnel. |
| Key Account Revenue Concentration | Donut | `tq-sales-invoices` | `sum(base_net_total)` by `customer_name` | Report: Sales Analytics, group by customer. |
| Top Sales Reps by Revenue | Row | `tq-sales-invoices` | `sum(base_net_total)` by `owner` (document owner, not Sales Person) | Sales Invoice list grouped by owner, or Sales Analytics if grouped by owner. This is not the Sales Team child table. |
| Headcount by Department | Bar | `tq-employees` | `count(name)` by `department` | Employee list, status Active, group by department. |
| Operating Costs, per Month | Line | `tq-gl-pl` | `sum(operating_cost)` by `posting_date` month | Report: Profit and Loss Statement, periodicity monthly. |

## Other dashboards in this workbook

Same two unbound filters. These are the detail boards the command-center cards were meant to open.

| Dashboard | Charts |
| --- | --- |
| Pending Sales Orders | Pending Sales Orders Value; table Pending Orders by Customer (`customer`, `status`, `delivery_date`, pending value; `is_pending = 1`) |
| Total Sales Orders | Total Sales Orders (placed twice); bar Sales Orders by Status (`count` by `status`) |
| Total Stock | Total Stock Value; Stock SKUs; Stock Value by Warehouse |
| Total A/R | Total AR; AR Ageing |
| Total A/P | Total AP |
| PDC Pending Payable | PDC Pending Payable; table Pending PDC Cheques (`reference_no`, `party`, `reference_date`, `custom_pdc_status`, `sum(base_paid_amount)`) |
| Cash in Hand | Cash in Hand; bar Cash and Bank by Account |
| Net Cash | Net Cash; Inflows; Outflows; Net Cash Flow; Cash and Bank by Account; Inflows vs Outflows, per Month |
| Cash in Bank | Cash in Bank; Cash and Bank by Account |
| Total Head Count | Headcount and Payroll; Headcount by Department |
| Salary Total | Payroll Cost |
| HR KPI | HR KPI; Headcount and Payroll; Payroll Cost; Headcount by Department |

Cash and Bank by Account is a bar of `sum(balance)` by `account` on `tq-cash-bank-gl`. Natural link: Account list filtered to account type Cash or Bank, or General Ledger for the clicked account.

## Defined but not on a dashboard

| Chart | Type | Query | Measure |
| --- | --- | --- | --- |
| Open Orders (`tc-total-so-open`) | Number | `tq-sales-orders` | `sum(is_pending)` |

Natural link if it is placed later: Sales Order list with the same pending statuses as Pending Sales Orders Value.
