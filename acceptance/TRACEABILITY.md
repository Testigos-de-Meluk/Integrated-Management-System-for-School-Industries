# Traceability matrix: user stories → tests

One row per user story of Workshop 1 (70; corrected numbering of `docs/workshops/Corrections/README.md`).
*Acceptance* counts the scenarios of its `.feature` (one per acceptance criterion): **auto** run by
pytest-bdd + Playwright in a real browser, **manual** (`@manual`) checked by people in the alpha
session because they depend on the clock, on the AI or on an empty system. *Backend* is the folder
or file of `backend/tests/` with its unit, use-case and API tests; *Browser (e2e)* is the file of
`e2e/tests/` (`*.spec.ts`) that walks through it. Every endpoint is also covered by the API tests
(`api-tests/`: Newman flows and Schemathesis), see `docs/testing/test-plan.md`.

Regenerate after changing a `.feature`: `python acceptance/traceability.py`.

| Story | Title | Feature | Criteria | Auto | Manual | Backend | Browser (e2e) |
|---|---|---|---:|---:|---:|---|---|
| 1.1 | Log in with email address and password | [US_1.1_log_in.feature](features/US_1.1_log_in.feature) | 8 | 8 | 0 | authentication | access |
| 1.2 | Link an authenticator app with a QR code | [US_1.2_link_authenticator.feature](features/US_1.2_link_authenticator.feature) | 6 | 4 | 2 | authentication | access |
| 1.3 | Enter the 6-digit code of the authenticator app | [US_1.3_verification_code.feature](features/US_1.3_verification_code.feature) | 5 | 5 | 0 | authentication | access |
| 1.4 | Access depends only on the role of the account | [US_1.4_roles.feature](features/US_1.4_roles.feature) | 5 | 5 | 0 | authentication | administration |
| 1.5 | Only one active session per account | [US_1.5_single_session.feature](features/US_1.5_single_session.feature) | 3 | 3 | 0 | authentication | access |
| 1.6 | The session closes after 15 minutes of inactivity | [US_1.6_inactivity.feature](features/US_1.6_inactivity.feature) | 4 | 0 | 4 | authentication | — |
| 1.7 | Automatic encrypted backup at the end of each workday | [US_1.7_daily_backup.feature](features/US_1.7_daily_backup.feature) | 4 | 0 | 4 | backups | — |
| 1.8 | Automatic rotation and purge of backups | [US_1.8_backup_retention.feature](features/US_1.8_backup_retention.feature) | 4 | 0 | 4 | backups | — |
| 1.9 | Email when the automatic backup fails | [US_1.9_backup_failure_email.feature](features/US_1.9_backup_failure_email.feature) | 3 | 0 | 3 | backups | — |
| 1.10 | Consult the inventory of backups | [US_1.10_backup_inventory.feature](features/US_1.10_backup_inventory.feature) | 5 | 4 | 1 | backups | administration |
| 1.11 | Filter the inventory of backups | [US_1.11_filter_backups.feature](features/US_1.11_filter_backups.feature) | 6 | 6 | 0 | backups | — |
| 1.12 | Download a stored backup | [US_1.12_download_backup.feature](features/US_1.12_download_backup.feature) | 3 | 3 | 0 | backups | — |
| 1.13 | Test a backup in an isolated environment before restoring it | [US_1.13_test_backup.feature](features/US_1.13_test_backup.feature) | 6 | 4 | 2 | backups | — |
| 1.14 | Confirm the restoration of a verified backup | [US_1.14_confirm_restoration.feature](features/US_1.14_confirm_restoration.feature) | 7 | 4 | 3 | backups | — |
| 1.15 | Consult the list of user accounts | [US_1.15_list_accounts.feature](features/US_1.15_list_accounts.feature) | 5 | 5 | 0 | user_accounts | — |
| 1.16 | Filter and search user accounts | [US_1.16_filter_accounts.feature](features/US_1.16_filter_accounts.feature) | 5 | 5 | 0 | user_accounts | — |
| 1.17 | Register new user accounts | [US_1.17_register_account.feature](features/US_1.17_register_account.feature) | 9 | 9 | 0 | user_accounts | administration |
| 1.18 | Modify user account details | [US_1.18_modify_account.feature](features/US_1.18_modify_account.feature) | 6 | 6 | 0 | user_accounts | — |
| 1.19 | Update the password of a user account | [US_1.19_change_password.feature](features/US_1.19_change_password.feature) | 4 | 4 | 0 | user_accounts | — |
| 1.20 | Deactivate user accounts without deleting them | [US_1.20_deactivate_account.feature](features/US_1.20_deactivate_account.feature) | 4 | 4 | 0 | user_accounts | — |
| 1.21 | Reactivate deactivated user accounts | [US_1.21_reactivate_account.feature](features/US_1.21_reactivate_account.feature) | 3 | 3 | 0 | user_accounts | — |
| 1.22 | Temporary lock after repeated failed attempts | [US_1.22_temporary_lock.feature](features/US_1.22_temporary_lock.feature) | 5 | 4 | 1 | user_accounts | — |
| 1.23 | Unlock a locked account | [US_1.23_unlock_account.feature](features/US_1.23_unlock_account.feature) | 4 | 4 | 0 | user_accounts | — |
| 1.24 | Run a backup at once | [US_1.24_backup_now.feature](features/US_1.24_backup_now.feature) | 5 | 5 | 0 | backups | administration |
| 1.25 | Consult and export the activity log | [US_1.25_activity_log.feature](features/US_1.25_activity_log.feature) | 6 | 6 | 0 | test_audit_log.py, test_audit_insert_only.py | administration |
| 1.26 | Home screen with what is pending today | [US_1.26_home.feature](features/US_1.26_home.feature) | 5 | 5 | 0 | reports | — |
| 1.27 | Weekly report | [US_1.27_weekly_report.feature](features/US_1.27_weekly_report.feature) | 6 | 5 | 1 | reports | — |
| 2.1 | Consult the product catalog | [US_2.1_consult_catalog.feature](features/US_2.1_consult_catalog.feature) | 5 | 4 | 1 | products | — |
| 2.2 | Filter the catalog | [US_2.2_filter_catalog.feature](features/US_2.2_filter_catalog.feature) | 5 | 5 | 0 | products | — |
| 2.3 | Register new products in the central catalog | [US_2.3_register_product.feature](features/US_2.3_register_product.feature) | 5 | 5 | 0 | products | administration |
| 2.4 | Modify the description and unit of a product | [US_2.4_modify_product.feature](features/US_2.4_modify_product.feature) | 6 | 6 | 0 | products | — |
| 2.5 | Deactivate products without deleting them | [US_2.5_deactivate_product.feature](features/US_2.5_deactivate_product.feature) | 6 | 6 | 0 | products | — |
| 2.6 | Reactivate deactivated products | [US_2.6_reactivate_product.feature](features/US_2.6_reactivate_product.feature) | 3 | 3 | 0 | products | — |
| 2.7 | Request a quotation in the public portal | [US_2.7_request_quotation.feature](features/US_2.7_request_quotation.feature) | 6 | 6 | 0 | quotations | business, keyboard |
| 2.8 | Download the quotation as PDF from the assistant | [US_2.8_download_quotation_pdf.feature](features/US_2.8_download_quotation_pdf.feature) | 4 | 3 | 1 | quotations | — |
| 2.9 | Receive the quotation by email | [US_2.9_email_quotation.feature](features/US_2.9_email_quotation.feature) | 4 | 3 | 1 | quotations | — |
| 2.10 | Each quotation of the assistant is registered | [US_2.10_quotation_registered.feature](features/US_2.10_quotation_registered.feature) | 3 | 3 | 0 | quotations | — |
| 2.11 | Suggested dispatch date | [US_2.11_suggested_dispatch_date.feature](features/US_2.11_suggested_dispatch_date.feature) | 5 | 5 | 0 | quotations | — |
| 2.12 | Confirm the suggested dispatch date | [US_2.12_confirm_dispatch_date.feature](features/US_2.12_confirm_dispatch_date.feature) | 3 | 3 | 0 | quotations | — |
| 2.13 | Adjust or enter the dispatch date | [US_2.13_adjust_dispatch_date.feature](features/US_2.13_adjust_dispatch_date.feature) | 5 | 5 | 0 | quotations | — |
| 2.14 | Consult the paginated list of customers | [US_2.14_list_customers.feature](features/US_2.14_list_customers.feature) | 5 | 4 | 1 | customers | — |
| 2.15 | Filter and search customers | [US_2.15_filter_customers.feature](features/US_2.15_filter_customers.feature) | 5 | 5 | 0 | customers | — |
| 2.16 | Register new customers | [US_2.16_register_customer.feature](features/US_2.16_register_customer.feature) | 6 | 6 | 0 | customers | administration |
| 2.17 | Modify customer information | [US_2.17_modify_customer.feature](features/US_2.17_modify_customer.feature) | 6 | 6 | 0 | customers | — |
| 2.18 | Deactivate customers without deleting them | [US_2.18_deactivate_customer.feature](features/US_2.18_deactivate_customer.feature) | 6 | 6 | 0 | customers | — |
| 2.19 | Unified profile of a customer | [US_2.19_customer_profile.feature](features/US_2.19_customer_profile.feature) | 4 | 4 | 0 | customers | — |
| 2.20 | History of quotations and work orders of a customer | [US_2.20_customer_history.feature](features/US_2.20_customer_history.feature) | 3 | 3 | 0 | customers | — |
| 2.21 | Consult the internal commercial notes of a customer | [US_2.21_consult_notes.feature](features/US_2.21_consult_notes.feature) | 5 | 5 | 0 | customers | — |
| 2.22 | Register an internal commercial note | [US_2.22_register_note.feature](features/US_2.22_register_note.feature) | 4 | 4 | 0 | customers | — |
| 2.23 | Modify an internal note I recorded | [US_2.23_modify_note.feature](features/US_2.23_modify_note.feature) | 4 | 4 | 0 | customers | — |
| 2.24 | Delete an internal note | [US_2.24_delete_note.feature](features/US_2.24_delete_note.feature) | 5 | 5 | 0 | customers | — |
| 2.25 | Consult the list of preliminary quotations | [US_2.25_list_quotations.feature](features/US_2.25_list_quotations.feature) | 4 | 4 | 0 | quotations | — |
| 2.26 | Filter the preliminary quotations | [US_2.26_filter_quotations.feature](features/US_2.26_filter_quotations.feature) | 6 | 6 | 0 | quotations | — |
| 2.27 | Approve a preliminary quotation | [US_2.27_approve_quotation.feature](features/US_2.27_approve_quotation.feature) | 7 | 7 | 0 | quotations | business, keyboard |
| 2.28 | Modify a preliminary quotation | [US_2.28_modify_quotation.feature](features/US_2.28_modify_quotation.feature) | 10 | 10 | 0 | quotations | — |
| 2.29 | Reject a preliminary quotation with a reason | [US_2.29_reject_quotation.feature](features/US_2.29_reject_quotation.feature) | 7 | 7 | 0 | quotations | — |
| 2.30 | Generated work orders enter the export queue | [US_2.30_export_queue.feature](features/US_2.30_export_queue.feature) | 4 | 4 | 0 | accounting_export | business |
| 2.31 | Consult the queue of work orders pending export | [US_2.31_consult_queue.feature](features/US_2.31_consult_queue.feature) | 3 | 2 | 1 | accounting_export | — |
| 2.32 | Filter the work orders of the queue | [US_2.32_filter_queue.feature](features/US_2.32_filter_queue.feature) | 5 | 5 | 0 | accounting_export | — |
| 2.33 | Select several work orders of the queue | [US_2.33_select_queue.feature](features/US_2.33_select_queue.feature) | 3 | 3 | 0 | accounting_export | — |
| 2.34 | Export the selected work orders into one file for Odoo | [US_2.34_odoo_file.feature](features/US_2.34_odoo_file.feature) | 7 | 6 | 1 | accounting_export | business |
| 2.35 | Consult the paginated list of work orders | [US_2.35_list_work_orders.feature](features/US_2.35_list_work_orders.feature) | 4 | 3 | 1 | work_orders | — |
| 2.36 | Filter the work orders | [US_2.36_filter_work_orders.feature](features/US_2.36_filter_work_orders.feature) | 6 | 6 | 0 | work_orders | — |
| 2.37 | Generate a work order from an approved quotation | [US_2.37_generate_work_order.feature](features/US_2.37_generate_work_order.feature) | 8 | 8 | 0 | work_orders | business |
| 2.38 | Modify an existing work order | [US_2.38_modify_work_order.feature](features/US_2.38_modify_work_order.feature) | 7 | 7 | 0 | work_orders | — |
| 2.39 | Annul a work order stating a reason | [US_2.39_annul_work_order.feature](features/US_2.39_annul_work_order.feature) | 6 | 6 | 0 | work_orders | — |
| 2.40 | Update the status of a work order following its workflow | [US_2.40_work_order_status.feature](features/US_2.40_work_order_status.feature) | 7 | 7 | 0 | work_orders | business |
| 2.41 | Describe the need in my own words | [US_2.41_ai_free_text.feature](features/US_2.41_ai_free_text.feature) | 6 | 0 | 6 | quotations | — |
| 2.42 | Upload an exported WhatsApp chat | [US_2.42_whatsapp_upload.feature](features/US_2.42_whatsapp_upload.feature) | 8 | 2 | 6 | price_history | — |
| 2.43 | Review the extracted price samples | [US_2.43_review_samples.feature](features/US_2.43_review_samples.feature) | 4 | 4 | 0 | price_history | — |
| **70** | | | **361** | **317** | **44** | | |
