"""Delay Predictor: Analyzes historical timing patterns to predict bottlenecks."""
from loaders import DataLoader
from datetime import timedelta
from collections import defaultdict


class DelayPredictor:
    def __init__(self):
        self.dl = DataLoader()
        self.history = self.dl.load_history()
        self.stats = self._compute_stats()

    def _compute_stats(self):
        """Compute average delays per step and department."""
        stats = defaultdict(lambda: {"times": [], "count": 0})
        for row in self.history:
            step = row.get("step", "unknown")
            dept = row.get("department", "unknown")
            key = f"{dept}:{step}"

            if step in ["closed", "delivery"]:
                continue  # Skip terminal states

            # Calculate duration for this step
            started = row.get("work_started_at")
            completed = row.get("completed_at")
            if started and completed:
                duration = (completed - started).total_seconds() / 3600  # hours
                stats[key]["times"].append(duration)
                stats[key]["count"] += 1

            # Also track became_ready to work_started
            ready = row.get("became_ready_at")
            if ready and started:
                wait = (started - ready).total_seconds() / 3600
                wait_key = f"{dept}:wait_before_{step}"
                stats[wait_key]["times"].append(wait)
                stats[wait_key]["count"] += 1

        # Compute averages
        result = {}
        for key, data in stats.items():
            if data["count"] > 0:
                result[key] = sum(data["times"]) / data["count"]
        return result

    def get_department_avg(self, department, step):
        """Get average hours for a department-step combination."""
        key = f"{department}:{step}"
        return self.stats.get(key, 24.0)  # Default 24h if unknown

    def predict_completion(self, request, current_step="request_received"):
        """Predict total hours until completion from current state."""
        # Simplified prediction based on typical chain
        chain_lengths = {
            "request_received": 7,    # 7 steps typically
            "manager_approval": 5,
            "dept_head_approval": 4,
            "budget_check": 3,
            "po_created": 2,
        }
        steps_remaining = chain_lengths.get(current_step, 7)
        avg_hours = sum(self.stats.values()) / max(len(self.stats), 1)
        return steps_remaining * avg_hours * 0.7  # Estimated

    def get_bottleneck_departments(self):
        """Identify departments with highest average delays."""
        dept_delays = defaultdict(list)
        for key, hours in self.stats.items():
            if ":wait_before_" in key:
                parts = key.split(":")
                if len(parts) >= 2:
                    dept_delays[parts[0]].append(hours)
        return {d: sum(h)/len(h) for d, h in dept_delays.items() if h}
