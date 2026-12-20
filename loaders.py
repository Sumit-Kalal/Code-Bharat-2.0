"""Data loader for CommPulse AI system."""
import json, csv, os, re
from datetime import datetime
from pathlib import Path

class DataLoader:
    """Loader for all mock corporate communication data."""

    def __init__(self, base_path="../ps2_mock_company"):
        self.base = Path(base_path)

    def load_requests(self):
        """Load inbox.json - list of communication requests."""
        with open(self.base / "requests" / "inbox.json") as f:
            return json.load(f)

    def load_history(self):
        """Load past_cases.csv - historical request processing timeline."""
        rows = []
        with open(self.base / "history" / "past_cases.csv") as f:
            for row in csv.DictReader(f):
                if row.get("completed_at"):
                    row["completed_at"] = datetime.fromisoformat(row["completed_at"])
                if row.get("work_started_at"):
                    row["work_started_at"] = datetime.fromisoformat(row["work_started_at"])
                if row.get("became_ready_at"):
                    row["became_ready_at"] = datetime.fromisoformat(row["became_ready_at"])
                rows.append(row)
        return rows

    def load_employees(self):
        """Load employees.csv - org structure with reporting lines."""
        with open(self.base / "org" / "employees.csv") as f:
            return list(csv.DictReader(f))

    def load_budgets(self):
        """Load budgets_2026Q4.csv - department budgets."""
        with open(self.base / "org" / "budgets_2026Q4.csv") as f:
            return list(csv.DictReader(f))

    def load_vendors(self):
        """Load vendors.csv - approved/blacklisted vendors."""
        with open(self.base / "org" / "vendors.csv") as f:
            return list(csv.DictReader(f))

    def load_policies(self):
        """Load all policy files from policies/ directory."""
        policies = {}
        policy_dir = self.base / "policies"
        for f in policy_dir.glob("*.md"):
            with open(f) as fp:
                policies[f.stem] = fp.read()
        return policies


def extract_amount(text):
    """Extract monetary amount from free text (handles INR formats: 70,000 and 1,80,000)."""
    # First, find all large numbers with commas
    # Indian format: 70,000 (one comma), 1,80,000 (two commas), 2,10,000 (two commas)

    # Pattern for amounts mentioned near currency indicators
    patterns = [
        r'(?:around|about|roughly)?\s*(\d{1,3}(?:,\d{2,3})*(?:,\d{3})?)\s*(?:-|shoudl|INR|rupees?|\$)?',
        r'(?:for|cost|price|total|amount)\s*[:：]?\s*(\d{1,3}(?:,\d{2,3})*(?:,\d{3})?)\s*(?:-|ish)?',
        r'quoted\s*(\d{1,3}(?:,\d{2,3})*(?:,\d{3})?)\s*(?:-|INR)?',
        r'Need\s+(?:a\s+)?\w+\s*,?\s*\d{1,3}(?:,\d{2,3})*(?:,\d{3})?',
    ]

    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            num_str = match.group(1) if match.lastindex else match.group(0)
            num_str = num_str.replace(',', '')
            try:
                val = int(num_str)
                if 100 <= val <= 10000000:  # Reasonable INR range
                    return val
            except ValueError:
                continue

    # Fallback: find any 4+ digit number that looks like an amount
    fallback = re.findall(r'\b(\d{4,})\b', text.replace(',', ''))
    if fallback:
        for f in fallback:
            val = int(f)
            if 100 <= val <= 10000000:
                return val
    return None


def extract_urgency(text):
    """Detect urgency level from text."""
    urgent_keywords = ['urgent', 'asap', 'immediately', 'today', 'rush', 'emergency']
    text_lower = text.lower()
    for kw in urgent_keywords:
        if kw in text_lower:
            return 'high'
    return 'normal'
