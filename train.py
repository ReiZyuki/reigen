import json
from pathlib import Path
from collections import Counter, defaultdict

DB_PATH = Path(__file__).with_name("patterns.db")
STATE_PATH = Path.home() / ".reigen" / "state.json"


def load_existing():
    if not DB_PATH.exists():
        old = {
            "names": [],
            "feedback": [],
            "last_pattern": None
        }
    else:
        with DB_PATH.open("r", encoding="utf-8") as f:
            old = json.load(f)

    if not isinstance(old, dict):
        raise ValueError("patterns.db ka format invalid hai.")

    names = old.get("names", [])
    feedback = old.get("feedback", [])
    last_pattern = old.get("last_pattern")

    if not isinstance(names, list) or not all(
        isinstance(name, str) and name for name in names
    ):
        raise ValueError("Training names ka format invalid hai.")
    if not isinstance(feedback, list):
        raise ValueError("Feedback ka format invalid hai.")

    # Preserve feedback and last-pattern state when retraining.
    if STATE_PATH.exists():
        with STATE_PATH.open("r", encoding="utf-8") as f:
            state = json.load(f)
        if not isinstance(state, dict):
            raise ValueError("ReiGen state file ka format invalid hai.")
        feedback = state.get("feedback", feedback)
        last_pattern = state.get("last_pattern", last_pattern)
        if not isinstance(feedback, list):
            raise ValueError("Runtime feedback ka format invalid hai.")

    return {
        "names": names,
        "feedback": feedback,
        "last_pattern": last_pattern
    }


def save_db(db):
    temp = DB_PATH.with_suffix(".tmp")

    with temp.open("w", encoding="utf-8") as f:
        json.dump(db, f, ensure_ascii=False, indent=2)

    temp.replace(DB_PATH)


def build_model(names):
    transitions_2 = defaultdict(Counter)
    transitions_3 = defaultdict(Counter)
    lengths = Counter()
    frequencies = Counter()

    for name in names:
        if not name:
            continue

        lengths[str(len(name))] += 1

        for char in name:
            frequencies[char] += 1

        sequence = "^^" + name + "$"

        for i in range(2, len(sequence)):
            char = sequence[i]

            transitions_2[sequence[i - 1]][char] += 1
            transitions_3[sequence[i - 2:i]][char] += 1

    return {
        "version": 3,
        "names": names,
        "training_count": len(names),
        "transitions_2": {
            key: dict(value)
            for key, value in transitions_2.items()
        },
        "transitions_3": {
            key: dict(value)
            for key, value in transitions_3.items()
        },
        "lengths": dict(lengths),
        "frequencies": dict(frequencies),
    }


def main():
    old = load_existing()

    names = old["names"]
    feedback = old["feedback"]
    last_pattern = old["last_pattern"]

    known = {name.casefold() for name in names}
    added = []

    print("\\n===== ReiGen Training =====")
    print("Names enter karo. Finish ke liye 'done' likho.\\n")

    while True:
        name = input("Name: ").strip()

        if name.lower() == "done":
            break

        if not name:
            continue

        if name.casefold() in known:
            print("Already exists.")
            continue

        known.add(name.casefold())
        names.append(name)
        added.append(name)

    if not names:
        print("No training data available.")
        return

    db = build_model(names)
    db["feedback"] = feedback
    db["last_pattern"] = last_pattern

    save_db(db)

    print("\\n===== Training Complete =====")
    print(f"New names: {len(added)}")
    print(f"Total names: {len(names)}")
    print(f"2-gram patterns: {len(db['transitions_2'])}")
    print(f"3-gram patterns: {len(db['transitions_3'])}")
    print(f"Feedback records preserved: {len(feedback)}")


if __name__ == "__main__":
    main()
