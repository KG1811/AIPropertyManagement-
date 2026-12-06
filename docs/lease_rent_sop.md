# Lease Renewal & Rent Reminder SOP
1. **Daily Sweep**: Runs automatically via n8n (`lease_rent_workflow.json`) or `scripts/run_scheduler.py`, or manually via Dashboard buttons.
2. **Lease Renewals**: Sends 60-day, 30-day, 7-day urgent, and Expired notifications. Never auto-renews contracts or alters legal terms.
3. **Rent Reminders**: Sends 5-day upcoming, due-date, 3-day overdue, and 7-day overdue escalation notices. Paid payments are strictly excluded.
