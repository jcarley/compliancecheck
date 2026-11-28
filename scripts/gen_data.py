#!/usr/bin/env python3
"""Generate a large, deterministic data file for stress testing compliancecheck.

The output has the same shape as data.json (company, employees, devices) and
contains a multi-level management hierarchy, macOS/windows/linux devices, and
a small, known number of injected policy violations. A summary of the injected
violations is printed to stderr so the app's output can be checked against it.

Usage:
    python3 scripts/gen_data.py [--employees 5000] [--seed 42] [--output stress_data.json]
"""

import argparse
import json
import math
import random
import sys
import uuid

FIRST_NAMES = [
    "Alice", "Bob", "Carol", "Dave", "Erin", "Frank", "Grace", "Henry", "Ivy", "John",
    "Kara", "Liam", "Maya", "Noah", "Olga", "Paul", "Quinn", "Rosa", "Sam", "Tara",
    "Uma", "Victor", "Wendy", "Xavier", "Yara", "Zane", "Aisha", "Bruno", "Chen", "Diego",
    "Elena", "Farah", "Gus", "Hana", "Ines", "Jamal", "Kenji", "Lena", "Mateo", "Nia",
]
LAST_NAMES = [
    "Smith", "Johnson", "Lee", "Garcia", "Brown", "Nguyen", "Patel", "Kim", "Lopez", "Clark",
    "Lewis", "Walker", "Hall", "Young", "Allen", "King", "Wright", "Scott", "Green", "Adams",
    "Baker", "Nelson", "Carter", "Mitchell", "Perez", "Roberts", "Turner", "Phillips", "Campbell", "Parker",
]

IC_TYPES = ["developer", "qa", "designer", "devops", "support"]
IC_WEIGHTS = [50, 20, 10, 10, 10]

NUM_VPS = 6
LINE_MANAGERS_PER_DIRECTOR = 5
AVG_REPORTS_PER_LINE_MANAGER = 7.5
MIN_REPORTS = 3
MAX_REPORTS = 12

UNDERSTAFFED_MANAGER_RATE = 0.02
NO_DEVICE_RATE = 0.03
SECOND_DEVICE_RATE = 0.25
OLD_MACOS_RATE = 0.03
UNREADABLE_VERSION_RATE = 0.003
ORPHAN_DEVICE_RATE = 0.01

OLD_MACOS_VERSIONS = ["10.15.7", "11.4", "11.0.1"]
UNREADABLE_VERSIONS = ["14.x", "", "beta", "14.1.2.3"]
WINDOWS_VERSIONS = ["10.0.19045", "10.0.22621", "11.0.22631", "11.0.26100"]
LINUX_VERSIONS = ["20.04", "22.04", "22.04.4", "24.04", "24.04.1"]


class Generator:
    def __init__(self, seed):
        self.rng = random.Random(seed)
        self.employees = []
        self.devices = []
        self.stats = {
            "understaffed_managers": 0,
            "employees_without_device": 0,
            "old_macos_devices": 0,
            "unreadable_versions": 0,
            "orphan_devices": 0,
        }

    def new_id(self):
        return str(uuid.UUID(int=self.rng.getrandbits(128), version=4))

    def name(self):
        return f"{self.rng.choice(FIRST_NAMES)} {self.rng.choice(LAST_NAMES)}"

    def add_employee(self, employee_type, manager_id):
        employee = {
            "id": self.new_id(),
            "name": self.name(),
            "employee_type": employee_type,
            "manager_id": manager_id,
        }
        self.employees.append(employee)
        return employee

    def add_device(self, employee_id, operating_system, version):
        self.devices.append({
            "id": self.new_id(),
            "employee_id": employee_id,
            "operating_system": operating_system,
            "version": version,
        })

    def macos_version(self):
        roll = self.rng.random()
        if roll < UNREADABLE_VERSION_RATE:
            self.stats["unreadable_versions"] += 1
            return self.rng.choice(UNREADABLE_VERSIONS)
        if roll < UNREADABLE_VERSION_RATE + OLD_MACOS_RATE:
            self.stats["old_macos_devices"] += 1
            return self.rng.choice(OLD_MACOS_VERSIONS)

        major = self.rng.randint(12, 15)
        minor = self.rng.randint(0, 7)
        if self.rng.random() < 0.5:
            return f"{major}.{minor}"
        return f"{major}.{minor}.{self.rng.randint(1, 3)}"

    def build_hierarchy(self, total):
        # Everyone below the CEO and VPs is a director, line manager, or IC.
        remaining = total - 1 - NUM_VPS
        line_count = round(remaining / (1 + AVG_REPORTS_PER_LINE_MANAGER + 1 / LINE_MANAGERS_PER_DIRECTOR))
        director_count = math.ceil(line_count / LINE_MANAGERS_PER_DIRECTOR)
        ic_count = remaining - director_count - line_count

        if director_count < NUM_VPS * MIN_REPORTS or ic_count < line_count * MIN_REPORTS:
            sys.exit(f"--employees {total} is too small to build the hierarchy; use at least 500")

        ceo = self.add_employee("manager", None)
        vps = [self.add_employee("manager", ceo["id"]) for _ in range(NUM_VPS)]
        directors = [
            self.add_employee("manager", vps[i % NUM_VPS]["id"]) for i in range(director_count)
        ]
        line_managers = [
            self.add_employee("manager", directors[i % director_count]["id"])
            for i in range(line_count)
        ]

        # A few line managers are understaffed (0-2 reports); the rest get 3-12.
        understaffed_count = max(1, round(line_count * UNDERSTAFFED_MANAGER_RATE))
        understaffed = self.rng.sample(line_managers, understaffed_count)
        understaffed_ids = {m["id"] for m in understaffed}
        normal = [m for m in line_managers if m["id"] not in understaffed_ids]
        self.stats["understaffed_managers"] = understaffed_count

        slots = {m["id"]: self.rng.randint(0, MIN_REPORTS - 1) for m in understaffed}
        for m in normal:
            slots[m["id"]] = MIN_REPORTS

        extra = ic_count - sum(slots.values())
        if extra > len(normal) * (MAX_REPORTS - MIN_REPORTS):
            sys.exit("not enough line managers to hold all ICs under MAX_REPORTS")
        open_managers = [m["id"] for m in normal]
        while extra > 0:
            idx = self.rng.randrange(len(open_managers))
            manager_id = open_managers[idx]
            slots[manager_id] += 1
            extra -= 1
            if slots[manager_id] == MAX_REPORTS:
                open_managers[idx] = open_managers[-1]
                open_managers.pop()

        for manager_id, count in slots.items():
            for _ in range(count):
                ic_type = self.rng.choices(IC_TYPES, weights=IC_WEIGHTS)[0]
                self.add_employee(ic_type, manager_id)

    def build_devices(self):
        for employee in self.employees:
            if self.rng.random() < NO_DEVICE_RATE:
                self.stats["employees_without_device"] += 1
                continue

            self.add_device(employee["id"], "macos", self.macos_version())

            if self.rng.random() < SECOND_DEVICE_RATE:
                if self.rng.random() < 0.5:
                    self.add_device(employee["id"], "windows", self.rng.choice(WINDOWS_VERSIONS))
                else:
                    self.add_device(employee["id"], "linux", self.rng.choice(LINUX_VERSIONS))

        # Devices whose owner does not exist. Their OS/version are irrelevant to the
        # checks (the orphan branch runs before the version check), so keep them valid.
        orphan_count = max(1, round(len(self.employees) * ORPHAN_DEVICE_RATE))
        for _ in range(orphan_count):
            os_name = self.rng.choice(["macos", "windows", "linux"])
            version = {
                "macos": "14.5",
                "windows": self.rng.choice(WINDOWS_VERSIONS),
                "linux": self.rng.choice(LINUX_VERSIONS),
            }[os_name]
            self.add_device(self.new_id(), os_name, version)
        self.stats["orphan_devices"] = orphan_count

    def generate(self, total):
        company = {"id": self.new_id(), "name": "Secureframe"}
        self.build_hierarchy(total)
        self.build_devices()
        # Shuffle so records are not in tree order, as they would not be in real exports.
        self.rng.shuffle(self.employees)
        self.rng.shuffle(self.devices)
        return {"company": company, "employees": self.employees, "devices": self.devices}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--employees", type=int, default=5000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", default="stress_data.json")
    args = parser.parse_args()

    gen = Generator(args.seed)
    data = gen.generate(args.employees)

    with open(args.output, "w") as f:
        json.dump(data, f, indent=2)
        f.write("\n")

    managers = sum(1 for e in data["employees"] if e["employee_type"] == "manager")
    by_os = {}
    for d in data["devices"]:
        by_os[d["operating_system"]] = by_os.get(d["operating_system"], 0) + 1

    print(f"wrote {args.output}", file=sys.stderr)
    print(f"  employees: {len(data['employees'])} ({managers} managers)", file=sys.stderr)
    print(f"  devices:   {len(data['devices'])} {by_os}", file=sys.stderr)
    print("  expected violations:", file=sys.stderr)
    for key, value in gen.stats.items():
        print(f"    {key}: {value}", file=sys.stderr)
    print(f"    total: {sum(gen.stats.values())}", file=sys.stderr)


if __name__ == "__main__":
    main()
