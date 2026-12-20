"""Request Router: classifies requests and determines the approval chain."""
from loaders import DataLoader, extract_amount, extract_urgency


class RequestRouter:
    def __init__(self):
        self.dl = DataLoader()
        self.employees = {e["id"]: e for e in self.dl.load_employees()}

    def classify_request(self, request):
        """Extract amount, urgency, and vendor from a request body."""
        body = request.get("body", "")
        amount = extract_amount(body)
        urgency = extract_urgency(body)
        return {"amount": amount, "urgency": urgency}

    def get_approval_chain(self, requester_id, amount):
        """Determine the approval chain per P01 matrix and org chart."""
        if amount is None:
            return {"error": "No amount found", "chain": []}

        requester = self.employees.get(requester_id)
        if not requester:
            return {"error": "Unknown requester", "chain": []}

        chain = []
        if amount <= 25000:
            chain = [("Line Manager", requester["reports_to"])]
        elif amount <= 100000:
            dept_head = self._find_dept_head(requester["department"])
            chain = [("Dept Head", dept_head)]
        elif amount <= 500000:
            dept_head = self._find_dept_head(requester["department"])
            chain = [
                ("Dept Head", dept_head),
                ("Finance Head", self._find_role("Finance Head")),
            ]
        else:
            dept_head = self._find_dept_head(requester["department"])
            chain = [
                ("Dept Head", dept_head),
                ("Finance Head", self._find_role("Finance Head")),
                ("Director", self._find_role("Director")),
            ]
        return {"chain": chain}

    def _find_dept_head(self, department):
        for e in self.employees.values():
            if e["role"] == "Department Head" and e["department"] == department:
                return e["id"]
        return None

    def _find_role(self, role_title):
        for e in self.employees.values():
            if e["role"] == role_title:
                return e["id"]
        return None

    def route(self, request):
        """Full routing: classify + approval chain + warnings."""
        info = self.classify_request(request)
        result = {"request_id": request["id"], **info}

        if info["amount"] is not None:
            approval = self.get_approval_chain(request["from_id"], info["amount"])
            result["approval_chain"] = approval.get("chain", [])
        else:
            result["approval_chain"] = []
            result["note"] = "Amount unclear - needs human review"

        if info["urgency"] == "high":
            result["flag"] = "URGENT: escalate immediately"
        return result
