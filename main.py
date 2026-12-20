#!/usr/bin/env python3
"""CommPulse AI - Corporate Communication Improvement System

Features:
1. Request routing (auto-approval chain generation)
2. Delay prediction (bottleneck identification)
3. Policy question answering
4. Dynamic ticket management
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from loaders import DataLoader
from router import RequestRouter
from delay_predictor import DelayPredictor
from policy_bot import PolicyBot
from tickets import TicketAPI


def demo_routing():
    """Demo: Show request routing and approval chains."""
    print("\n=== ROUTING DEMO ===")
    dl = DataLoader()
    router = RequestRouter()
    requests = dl.load_requests()

    for req in requests[:3]:
        routed = router.route(req)
        amt = routed.get('amount')
        amt_str = f"{amt:,} INR" if amt else "Not specified"
        print(f"{req['id']}: {amt_str} -> {routed['urgency']}")
        if routed['approval_chain']:
            print(f"  Chain: {' -> '.join([f'{a[0]}({a[1]})' for a in routed['approval_chain']])}")


def demo_tickets():
    """Demo: Create and manage dynamic tickets."""
    print("\n=== TICKET MANAGEMENT DEMO ===")
    api = TicketAPI(data_dir='data')

    # Create tickets
    t1 = api.create_request('E01', 'New laptop needed', 'My laptop keeps crashing, need new one around 70,000')
    t2 = api.create_request('E03', 'Office chairs', 'Need 50 chairs before 15th, quoted 1,80,000')

    print(f"Created tickets: {t1}, {t2}")

    # Show who sees what
    my_tickets = api.get_my_tickets('E05')
    print(f"E05 (Dept Head) sees {len(my_tickets)} tickets:")
    for t in my_tickets:
        print(f"  {t['id']}: {t['title']}")


def demo_delay_prediction():
    """Demo: Show bottleneck analysis."""
    print("\n=== DELAY PREDICTION DEMO ===")
    predictor = DelayPredictor()
    bottlenecks = predictor.get_bottleneck_departments()

    print("Average delay by department:")
    for dept, delay in sorted(bottlenecks.items(), key=lambda x: -x[1])[:5]:
        print(f"  {dept}: {delay:.1f} hours")


def demo_policy_qa():
    """Demo: Show policy question answering."""
    print("\n=== POLICY QA DEMO ===")
    policy_bot = PolicyBot()
    dl = DataLoader()
    requests = dl.load_requests()

    answered = 0
    for req in requests[:5]:
        answer = policy_bot.answer_question(req)
        if answer['policy']:
            print(f"{req['id']}: {answer['policy']}")
            answered += 1
    print(f"Policy questions answered: {answered}/5")


def main():
    """Run full demonstration."""
    print("=" * 60)
    print("CommPulse AI - Communication Optimization Engine")
    print("=" * 60)

    dl = DataLoader()
    requests = dl.load_requests()
    history = dl.load_history()
    employees = dl.load_employees()

    print(f"\nData: {len(requests)} requests, {len(history)} history records, {len(employees)} employees")

    demo_routing()
    demo_tickets()
    demo_delay_prediction()
    demo_policy_qa()

    print("\n" + "=" * 60)
    print("Demo complete. System operational.")
    print("=" * 60)


if __name__ == "__main__":
    main()
