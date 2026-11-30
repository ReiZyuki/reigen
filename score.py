try:
    from .core import load_db, save_db, rg
except ImportError:
    from core import load_db, save_db, rg


def main():
    print("\n===== ReiGen Score =====\n")

    db = load_db()
    pattern = db.get("last_pattern")

    if not pattern:
        print("No previous pattern found.")
        print("Pehle test.py se rg() run karo.")
        return

    print(f"Using pattern: {pattern}\n")

    names = rg(f"{pattern}:5:score")

    new_feedback = []

    for index, name in enumerate(names, 1):
        print(f"\nName {index}/5")
        print(f"  {name}")

        while True:
            try:
                rating = int(input("Rate (0-10): "))

                if 0 <= rating <= 10:
                    break

                print("Rating 0 se 10 ke beech honi chahiye.")

            except ValueError:
                print("Sirf number enter karo.")

        new_feedback.append({
            "name": name,
            "rating": rating,
            "pattern": pattern
        })

    # Latest database load karo, phir feedback append karo.
    db = load_db()
    db.setdefault("feedback", [])
    db["feedback"].extend(new_feedback)

    save_db(db)

    average = sum(x["rating"] for x in new_feedback) / len(new_feedback)

    print("\n===== Feedback Saved =====")
    print(f"Names rated: {len(new_feedback)}")
    print(f"Average rating: {average:.1f}/10")
    print(f"Total feedback records: {len(db['feedback'])}")


if __name__ == "__main__":
    main()