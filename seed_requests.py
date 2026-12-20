#!/usr/bin/env python3
"""Seed tickets for all 18 users in the comm-ai-system."""
import json
from datetime import datetime
from pathlib import Path
import re

DATA_DIR = Path(__file__).parent / "data"
TICKETS_FILE = DATA_DIR / "tickets.json"

USERS = {
    "E01": "Rohan Desai", "E02": "Neha Kulkarni", "E03": "Imran Shaikh",
    "E04": "Kiran Patil", "E05": "Ms Fernandes", "E06": "Suresh Hegde",
    "E07": "Anita Joshi", "E08": "Priya Nair", "E09": "Vikram Rao",
    "E10": "Mr Shetty", "E11": "Lakshmi Iyer", "E12": "Arjun Mehta",
    "E13": "Divya Bhat", "E14": "Manjunath Gowda", "E15": "Farhan Khan",
    "E16": "Shweta Pawar", "E17": "Rahul Verma", "E18": "Zoya Singh"
}

DEPARTMENTS = {
    "E01": "Engineering", "E02": "Engineering", "E03": "Operations",
    "E04": "Admin", "E05": "Engineering", "E06": "Operations",
    "E07": "Admin", "E08": "IT", "E09": "IT", "E10": "Finance",
    "E11": "Finance", "E12": "Management", "E13": "Procurement",
    "E14": "Procurement", "E15": "HR", "E16": "Engineering",
    "E17": "Operations", "E18": "IT"
}

ROLES = {
    "E01": "Developer", "E02": "Developer", "E03": "Coordinator",
    "E04": "Operations Coordinator", "E05": "Department Head",
    "E06": "Department Head", "E07": "Department Head", "E08": "IT Manager",
    "E09": "Department Head", "E10": "Finance Controller", "E11": "Finance Head",
    "E12": "Director", "E13": "Procurement Officer", "E14": "Procurement Head",
    "E15": "HR Head", "E16": "Team Lead", "E17": "Team Lead", "E18": "Support Engineer"
}

REPORTS_TO = {"E01": "E05", "E02": "E05", "E03": "E06", "E04": "E05", "E17": "E06", "E18": "E07"}

TICKET_TYPES = [
    # Low amount tickets (< 25k) - single approver (manager)
    ("Laptop repair request", "Need urgent repair for laptop keyboard, around ₹15,000 for parts and labor"),
    ("Office stationery", "Request for pens, notebooks, and staplers - total around ₹3,500"),
    ("Team lunch budget", "Planning team lunch for E16 team - need budget approval ₹18,000"),
    ("Conference room booking", "Book conference room with projector setup for client demo on Friday"),
    ("IT helpdesk support", "Need setup for new monitor for E18 workstation, around ₹8,000"),
    ("Uniform procurement", "Need safety uniforms for operations team - ₹12,000 for 20 sets"),
    ("Parking pass renewal", "Annual parking pass renewal for E04 - ₹9,500"),
    ("Software license", "Need renewal of Jira license for team - ₹22,000"),
    ("Plant purchase", "Office plants for new workspace area - ₹4,200"),
    ("Water cooler service", "Monthly water cooler maintenance service - ₹6,500"),
    # Medium amount (25k-100k) - dept head approval
    ("Server upgrade", "Need new server RAM and SSD upgrade - quoted ₹75,000"),
    ("Conference registration", "Register E01 and E02 for TechConf 2026 - ₹45,000 total"),
    ("Desk furniture", "Ergonomic chairs for new hires - 5 chairs at ₹18,000 each = ₹90,000"),
    ("Training course", "AWS certification training for E02 - ₹38,000 course fees"),
    ("Security audit", "External security audit for Q4 compliance - ₹65,000"),
    ("Catering service", "Client appreciation lunch - ₹32,000 for 30 people"),
    ("New hire onboarding", "Onboarding kit for 2 new hires including laptops - ₹55,000"),
    ("Vendor evaluation trip", "Travel to evaluate manufacturing vendor - ₹48,000 total"),
    ("Legal consultation", "Contract review for new supplier agreement - ₹28,000"),
    # High amount (100k-500k) - dept head + finance
    ("Data center migration", "Migrate on-prem servers to hybrid cloud - budget ₹350,000"),
    ("Office renovation", "Q2 office renovation - new partitions and flooring - ₹420,000"),
    ("ERP system upgrade", "SAP S/4HANA licensing and implementation - ₹480,000"),
    ("Security infrastructure", "Deploy enterprise-grade firewalls - ₹290,000"),
    ("HR software subscription", "BambooHR premium plan for 25 employees - ₹180,000"),
    ("Marketing campaign", "Q4 digital marketing campaign across 3 channels - ₹320,000"),
    # Very high amount (500k+) - dept head + finance + director
    ("Office expansion", "Expand to new 5,000 sq ft office space - ₹650,000 deposit"),
    ("R&D project funding", "AI research project budget for next 6 months - ₹1,200,000"),
    ("Fleet vehicle purchase", "5 new company vehicles for field staff - ₹750,000"),
    ("Insurance policy", "Annual comprehensive business insurance renewal - ₹580,000"),
]


def seed_tickets():
    """Generate tickets for all 18 users."""
    tickets = {"tickets": {}, "next_id": 1}

    for i, (title, body) in enumerate(TICKET_TYPES):
        user_id = list(USERS.keys())[i % len(USERS)]
        ticket_id = "T" + str(tickets["next_id"]).zfill(4)
        tickets["next_id"] += 1

        amount = None
        match = re.search(r"₹\s?([\d,]+)", body)
        if match:
            amount = int(match.group(1).replace(",", ""))

        dept_head_id = None
        for uid, role in ROLES.items():
            if role == "Department Head" and DEPARTMENTS[uid] == DEPARTMENTS[user_id]:
                dept_head_id = uid
                break

        finance_head_id = "E11" if DEPARTMENTS[user_id] != "Finance" else None
        director_id = "E12" if amount and amount > 500000 else None

        if amount is None or amount <= 25000:
            approvers = [REPORTS_TO.get(user_id, user_id)]
        elif amount <= 100000:
            approvers = [dept_head_id] if dept_head_id else []
        elif amount <= 500000:
            approvers = [a for a in [dept_head_id, finance_head_id] if a]
        else:
            approvers = [a for a in [dept_head_id, finance_head_id, director_id] if a]

        ticket = {
            "id": ticket_id,
            "created_at": datetime.now().isoformat(),
            "requester_id": user_id,
            "title": title,
            "body": body,
            "amount": amount,
            "status": "open",
            "assignee_ids": [],
            "approvers": approvers,
            "recipients": [user_id] + approvers,
            "notifications_sent": [],
            "history": []
        }
        tickets["tickets"][ticket_id] = ticket

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(TICKETS_FILE, "w") as f:
        json.dump(tickets, f, indent=2)

    print(f"Seeded {len(tickets['tickets'])} tickets for 18 users")


if __name__ == "__main__":
    seed_tickets()