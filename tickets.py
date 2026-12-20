"""Ticket Management System for CommPulse AI.

Provides dynamic ticket creation, assignment, and notification features with
approval pipeline support and workflow state management.
"""
import json, os
from datetime import datetime
from pathlib import Path
from loaders import DataLoader, extract_amount

WORKFLOW_STAGES = [
    'submitted', 'classified', 'routed', 'assigned',
    'awaiting_ack', 'awaiting_approval', 'approved', 'rejected',
    'in_progress', 'resolved', 'closed'
]

class TicketSystem:
    """Manages dynamic tickets with fine-grained access control and approval pipeline."""

    def __init__(self, data_dir=None):
        self.data_dir = Path(data_dir or "data")
        self.tickets_file = self.data_dir / "tickets.json"
        self.tickets_file.parent.mkdir(parents=True, exist_ok=True)
        self.employees = self._load_employees()
        self.tickets = self._load_tickets()

    def _load_employees(self):
        users_file = self.data_dir / "users.json"
        if users_file.exists():
            with open(users_file) as f:
                users = json.load(f)
            return users
        return {}

    def _load_tickets(self):
        if self.tickets_file.exists():
            with open(self.tickets_file) as f:
                data = json.load(f)
                for tid, t in data.get('tickets', {}).items():
                    t.setdefault('workflow_stage', 'submitted')
                    t.setdefault('work_history', [])
                    t.setdefault('history', [])
                    t.setdefault('notifications_sent', [])
                    if 'current_approver' not in t:
                        t['current_approver'] = t.get('approvers', [None])[0] if t.get('approvers') else None
                    if 'requester_name' not in t and 'requester_id' in t:
                        requester = self.employees.get(t['requester_id'], {})
                        t['requester_name'] = requester.get('name', t['requester_id'])
                    if 'department' not in t and 'requester_id' in t:
                        requester = self.employees.get(t['requester_id'], {})
                        t['department'] = requester.get('department', 'Unknown')
                    if 'last_activity' not in t:
                        t['last_activity'] = t.get('created_at', '')
                return data
        return {"tickets": {}, "next_id": 1}

    def _save_tickets(self):
        with open(self.tickets_file, 'w') as f:
            json.dump(self.tickets, f, indent=2, default=str)

    def create_ticket(self, requester_id, title, body, assignee_ids=None):
        ticket_id = "T" + str(self.tickets['next_id']).zfill(4)
        self.tickets['next_id'] += 1

        amount = extract_amount(body)
        approvers = self._get_approvers(requester_id, amount)
        recipients = {requester_id}
        if assignee_ids:
            recipients.update(assignee_ids)
        recipients.update(approvers)

        now = datetime.now()
        requester = self.employees.get(requester_id, {})

        ticket = {
            "id": ticket_id,
            "created_at": now.isoformat(),
            "requester_id": requester_id,
            "requester_name": requester.get('name', requester_id),
            "department": requester.get('department', 'Unknown'),
            "title": title,
            "body": body,
            "amount": amount,
            "status": "open",
            "workflow_stage": "submitted",
            "assignee_ids": assignee_ids or [],
            "approvers": approvers,
            "current_approver": approvers[0] if approvers else None,
            "recipients": list(recipients),
            "work_history": [],
            "history": [],
            "notifications_sent": [],
            "last_activity": now.isoformat()
        }

        ticket['work_history'].append({
            "at": now.isoformat(),
            "stage": "submitted",
            "by": requester_id,
            "details": "Request submitted"
        })

        self.tickets["tickets"][ticket_id] = ticket
        self._save_tickets()
        return ticket_id

    def _get_approvers(self, requester_id, amount):
        requester = self.employees.get(requester_id)
        if not requester:
            return []

        if amount is None:
            return [requester.get("reports_to")] if requester.get("reports_to") else []

        approvers = []
        if amount <= 25000:
            approvers = [requester.get("reports_to")] if requester.get("reports_to") else []
        elif amount <= 100000:
            dept_head = self._find_dept_head(requester.get("department"))
            approvers = [dept_head] if dept_head else []
        elif amount <= 500000:
            dept_head = self._find_dept_head(requester.get("department"))
            finance_head = self._find_role("Finance Head")
            approvers = [a for a in [dept_head, finance_head] if a]
        else:
            dept_head = self._find_dept_head(requester.get("department"))
            finance_head = self._find_role("Finance Head")
            director = self._find_role("Director")
            approvers = [a for a in [dept_head, finance_head, director] if a]

        return [a for a in approvers if a]

    def _find_dept_head(self, department):
        for e in self.employees.values():
            if e.get("role") == "Department Head" and e.get("department") == department:
                return e.get("id")
        return None

    def _find_role(self, role_title):
        for e in self.employees.values():
            if e.get("role") == role_title:
                return e.get("id")
        return None

    def get_tickets_for_user(self, user_id):
        relevant = []
        for ticket in self.tickets["tickets"].values():
            if (user_id in ticket.get("recipients", []) or
                user_id in ticket.get("assignee_ids", []) or
                user_id in ticket.get("approvers", []) or
                user_id == ticket.get("requester_id")):
                relevant.append(ticket)
        return relevant

    def notify_user(self, user_id, message, ticket_id=None):
        ticket = self.tickets["tickets"].get(ticket_id)
        if ticket:
            ticket.setdefault("notifications_sent", []).append({
                "to": user_id,
                "message": message,
                "at": datetime.now().isoformat()
            })
        print("NOTIF[" + user_id + "]: " + message)
        return True

    def search_tickets(self, query, user_id=None):
        results = []
        query_lower = query.lower()
        for ticket in self.tickets["tickets"].values():
            if (query_lower in ticket.get("title", "").lower() or
                query_lower in ticket.get("body", "").lower()):
                if user_id is None or user_id in ticket.get("recipients", []):
                    results.append(ticket)
        return results

    def update_status(self, ticket_id, new_status, updated_by, reason=None):
        ticket = self.tickets["tickets"].get(ticket_id)
        if ticket:
            old_status = ticket.get("status", "unknown")
            old_stage = ticket.get("workflow_stage", "unknown")
            ticket["status"] = new_status
            ticket["workflow_stage"] = new_status
            ticket["last_activity"] = datetime.now().isoformat()

            entry = {
                "at": datetime.now().isoformat(),
                "action": "status_change",
                "by": updated_by,
                "from": old_status,
                "to": new_status
            }
            if reason:
                entry["reason"] = reason
            ticket["history"].append(entry)
            self._save_tickets()
            return True
        return False

    def perform_approval_action(self, ticket_id, action, actor_id, reason=None, comment=None):
        ticket = self.tickets["tickets"].get(ticket_id)
        if not ticket:
            return None, "Ticket not found"

        user = self.employees.get(actor_id, {})
        is_approver = actor_id in ticket.get("approvers", [])
        is_admin = user.get("role") in ["Administrator", "Director", "Department Head"]
        is_requester = actor_id == ticket.get("requester_id")

        if not is_approver and not is_admin:
            return None, "Not authorized to perform this action"

        now = datetime.now()
        result = {"ticket_id": ticket_id, "actor": actor_id, "at": now.isoformat()}

        if action == "approve":
            ticket["status"] = "approved"
            ticket["workflow_stage"] = "approved"
            ticket["last_activity"] = now.isoformat()
            ticket["current_approver"] = None

            history_entry = {
                "at": now.isoformat(),
                "action": "approved",
                "by": actor_id,
                "to": "approved"
            }
            if comment:
                history_entry["comment"] = comment
            ticket["history"].append(history_entry)

            ticket.setdefault("notifications_sent", []).append({
                "to": ticket.get("requester_id"),
                "message": f"Your request '{ticket.get('title')}' has been approved",
                "at": now.isoformat()
            })
            self.notify_user(ticket.get("requester_id"), f"Request {ticket_id} approved", ticket_id)

            result["status"] = "approved"
            result["message"] = "Request approved successfully"

        elif action == "reject":
            ticket["status"] = "rejected"
            ticket["workflow_stage"] = "rejected"
            ticket["last_activity"] = now.isoformat()
            ticket["current_approver"] = None

            history_entry = {
                "at": now.isoformat(),
                "action": "rejected",
                "by": actor_id,
                "to": "rejected",
                "reason": reason or "Not specified"
            }
            if comment:
                history_entry["comment"] = comment
            ticket["history"].append(history_entry)

            self.notify_user(ticket.get("requester_id"), f"Request {ticket_id} rejected: {reason}", ticket_id)

            result["status"] = "rejected"
            result["reason"] = reason
            result["message"] = f"Request rejected: {reason}"

        elif action == "request_info":
            ticket["workflow_stage"] = "awaiting_info"
            ticket["last_activity"] = now.isoformat()

            history_entry = {
                "at": now.isoformat(),
                "action": "info_requested",
                "by": actor_id,
                "reason": reason or "Additional information needed"
            }
            if comment:
                history_entry["comment"] = comment
            ticket["history"].append(history_entry)

            self.notify_user(ticket.get("requester_id"), f"More info needed for {ticket_id}: {reason}", ticket_id)

            result["status"] = "awaiting_info"
            result["reason"] = reason
            result["message"] = "Information requested"

        elif action == "assign":
            ticket["assignee_ids"] = ticket.get("assignee_ids", []) + [actor_id]
            ticket["current_approver"] = actor_id
            ticket["last_activity"] = now.isoformat()

            history_entry = {
                "at": now.isoformat(),
                "action": "assigned",
                "by": actor_id,
                "details": "Assigned to approver"
            }
            ticket["history"].append(history_entry)

            result["status"] = "awaiting_approval"
            result["message"] = "Request reassigned"

        self._save_tickets()
        return result, None

class TicketAPI:
    def __init__(self, data_dir=None):
        self.system = TicketSystem(data_dir)

    def create_request(self, requester_id, title, body):
        return self.system.create_ticket(requester_id, title, body)

    def get_my_tickets(self, user_id):
        return self.system.get_tickets_for_user(user_id)

    def search(self, query, user_id=None):
        return self.system.search_tickets(query, user_id)

    def get_pending_for_user(self, user_id, role):
        return self.system.get_tickets_for_user(user_id)
