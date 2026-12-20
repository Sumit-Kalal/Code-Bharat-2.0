"""Policy Bot: Answers policy questions from request bodies."""
from loaders import DataLoader


class PolicyBot:
    def __init__(self):
        self.dl = DataLoader()
        self.policies = self.dl.load_policies()

    def answer_question(self, request, question_keywords=None):
        """Find relevant policy for a request's question."""
        body = request.get("body", "").lower()
        subject = request.get("subject", "").lower()
        combined = f"{subject} {body}"

        # Map common questions to policy files
        mappings = {
            "limit": "P01_approval_matrix",
            "approval": "P01_approval_matrix",
            "quote": "P02_quotes",
            "budget": "P04_budget",
            "vendor": "P05_split_purchases",  # vendor onboarding
            "sla": "P06_sla_escalation",
            "leave": "P07_delegation_leave",
            "authorisation": "P09_human_authorisation",
            "record": "P10_record",
            "purchase": "P03_vendors",
        }

        found_policy = None
        for keyword, policy in mappings.items():
            if keyword in combined:
                found_policy = policy
                break

        if found_policy and found_policy in self.policies:
            return {"answer": self.policies[found_policy], "policy": found_policy}
        return {"answer": "No direct policy match found. Consult HR or process owner.", "policy": None}

    def extract_question(self, request):
        """Extract the question from a request body."""
        body = request.get("body", "")
        subject = request.get("subject", "")

        # Look for question patterns
        questions = []
        for line in body.split('.'):
            if '?' in line or 'how' in line.lower() or 'what' in line.lower():
                questions.append(line.strip())
        if subject and '?' in subject:
            questions.insert(0, subject)
        return questions[0] if questions else None
