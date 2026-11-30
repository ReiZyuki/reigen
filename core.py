
import json
import random
import re
import inspect
from pathlib import Path
from collections import Counter, defaultdict

DB_PATH = Path(__file__).with_name("patterns.db")

START = "\x02"
END = "\x03"

DEFAULT_MAX_LENGTH = 15


# ==========================================
# DATABASE
# ==========================================

def load_db():
    if not DB_PATH.exists():
        raise FileNotFoundError(
            "patterns.db nahi mila. Pehle train.py run karo."
        )

    with DB_PATH.open("r", encoding="utf-8") as file:
        db = json.load(file)

    if not isinstance(db, dict):
        raise ValueError("patterns.db ka format invalid hai.")

    return db


def save_db(db):
    if not isinstance(db, dict):
        raise TypeError("Database dictionary honi chahiye.")

    temp_path = DB_PATH.with_suffix(
        DB_PATH.suffix + ".tmp"
    )

    with temp_path.open("w", encoding="utf-8") as file:
        json.dump(
            db,
            file,
            ensure_ascii=False,
            indent=2
        )

    temp_path.replace(DB_PATH)


def load_names():
    db = load_db()
    names = db.get("names")

    if not isinstance(names, list) or not names:
        raise ValueError(
            "Training names database mein nahi hain."
        )

    valid_names = [
        name for name in names
        if isinstance(name, str) and name
    ]

    if not valid_names:
        raise ValueError(
            "Database mein valid training names nahi hain."
        )

    return valid_names


# ==========================================
# MODEL
# ==========================================

def build_model(names):
    transitions_2 = defaultdict(Counter)
    transitions_3 = defaultdict(Counter)

    lengths = Counter()
    frequencies = Counter()

    for name in names:

        if not isinstance(name, str) or not name:
            continue

        lengths[len(name)] += 1
        frequencies.update(name)

        sequence = START + START + name + END

        for index in range(2, len(sequence)):

            char = sequence[index]

            transitions_2[
                sequence[index - 1]
            ][char] += 1

            transitions_3[
                sequence[index - 2:index]
            ][char] += 1

    if not lengths:
        raise ValueError(
            "Training data mein valid names nahi hain."
        )

    return {
        "transitions_2": transitions_2,
        "transitions_3": transitions_3,
        "lengths": lengths,
        "frequencies": frequencies
    }


# ==========================================
# CHARACTER POSITION PARSER
# ==========================================

def parse_pattern(pattern):

    if not pattern:
        return {}

    constraints = {}
    index = 0

    while index < len(pattern):

        # New syntax: S1, Z3
        new_match = re.match(
            r"([A-Za-z])(\d+)",
            pattern[index:]
        )

        # Legacy syntax: 1S, 3Z
        old_match = re.match(
            r"(\d+)([A-Za-z])",
            pattern[index:]
        )

        if new_match:

            char, position_text = new_match.groups()
            index += new_match.end()

        elif old_match:

            position_text, char = old_match.groups()
            index += old_match.end()

        else:
            raise ValueError(
                "Invalid character pattern. "
                "Examples: S1, S1Z3 or 1S3Z"
            )

        position = int(position_text)

        if position < 1:
            raise ValueError(
                "Character position 1 se start honi chahiye."
            )

        if position in constraints:
            raise ValueError(
                f"Position {position} repeat hui hai."
            )

        constraints[position] = char

    return constraints


# ==========================================
# LENGTH SELECTOR
# ==========================================

def parse_length_selector(selector):

    # Default: 1 to 15 characters
    if selector is None:
        return 1, DEFAULT_MAX_LENGTH, None

    selector = selector.strip().lower()

    match = re.fullmatch(
        r"chr(<=|>=|<|>|)(\d+)",
        selector
    )

    if not match:
        raise ValueError(
            "Invalid length selector. "
            "Examples: chr8, chr<8, chr>5, "
            "chr<=8, chr>=5"
        )

    operator, number_text = match.groups()

    number = int(number_text)

    if number < 1:
        raise ValueError(
            "Character length minimum 1 honi chahiye."
        )

    # Exact length
    if operator == "":
        return number, number, number

    # Less than
    if operator == "<":

        if number <= 1:
            raise ValueError(
                "chr<1 ke liye koi valid positive length nahi hai."
            )

        return 1, number - 1, None

    # Greater than
    if operator == ">":
        return number + 1, None, None

    # Less than or equal
    if operator == "<=":
        return 1, number, None

    # Greater than or equal
    if operator == ">=":
        return number, None, None

    raise ValueError(
        "Unsupported length selector."
    )


# ==========================================
# COMMAND PARSER
# ==========================================

def parse_command(command):

    if not isinstance(command, str):
        raise TypeError(
            "Command string honi chahiye."
        )

    parts = [
        part.strip()
        for part in command.split(":")
    ]

    pattern = ""
    length_selector = None

    if len(parts) == 2:

        count_text, prefix = parts

    elif len(parts) == 3:

        # Pattern:count:name
        pattern_check = re.fullmatch(
            r"(?:(?:[A-Za-z]\d+)|(?:\d+[A-Za-z]))+",
            parts[0]
        )

        if pattern_check:

            pattern, count_text, prefix = parts

        else:

            # count:name:chr...
            count_text, prefix, length_selector = parts

    elif len(parts) == 4:

        pattern, count_text, prefix, length_selector = parts

    else:

        raise ValueError(
            'Formats: "10:name", '
            '"10:name:chr8", '
            '"S1:10:name:chr8"'
        )

    if not count_text.isdigit():
        raise ValueError(
            "Quantity integer honi chahiye."
        )

    count = int(count_text)

    if not 1 <= count <= 500:
        raise ValueError(
            "Quantity 1 se 500 ke beech honi chahiye."
        )

    if not prefix or not prefix.isidentifier():
        raise ValueError(
            "Output prefix valid Python identifier hona chahiye."
        )

    constraints = parse_pattern(pattern)

    minimum, maximum, exact = (
        parse_length_selector(length_selector)
    )

    if exact is not None and constraints:
        if max(constraints) > exact:
            raise ValueError(
                "Character position exact length se aage hai."
            )

    if maximum is not None and constraints:
        if max(constraints) > maximum:
            raise ValueError(
                "Character position selected length se aage hai."
            )

    return (
        count,
        prefix,
        constraints,
        minimum,
        maximum,
        exact,
        pattern
    )


# ==========================================
# CHARACTER GENERATION
# ==========================================

def weighted_choice(counter):

    choices = []
    weights = []

    for char, weight in counter.items():

        if char == END or weight <= 0:
            continue

        choices.append(char)
        weights.append(weight)

    if not choices:
        return None

    return random.choices(
        choices,
        weights=weights,
        k=1
    )[0]


def generate_character(result, model):

    transitions_2 = model["transitions_2"]
    transitions_3 = model["transitions_3"]

    # 3-character context
    if len(result) >= 2:

        char = weighted_choice(
            transitions_3.get(result[-2:], {})
        )

        if char is not None:
            return char

    # 2-character context
    if result:

        char = weighted_choice(
            transitions_2.get(result[-1], {})
        )

        if char is not None:
            return char

    else:

        char = weighted_choice(
            transitions_2.get(START, {})
        )

        if char is not None:
            return char

    # Character frequency fallback
    char = weighted_choice(
        model["frequencies"]
    )

    if char is None:
        raise ValueError(
            "No valid character patterns found."
        )

    return char


# ==========================================
# LENGTH SELECTION
# ==========================================

def select_length(model, minimum, maximum, exact):

    if exact is not None:
        return exact

    valid = {
        length: count
        for length, count in model["lengths"].items()
        if length >= minimum
        and (
            maximum is None
            or length <= maximum
        )
    }

    if not valid:

        # Honor the requested bounds even when
        # the training data has no matching length.
        if maximum is not None:
            return random.randint(minimum, maximum)

        return minimum

    return random.choices(
        list(valid.keys()),
        weights=list(valid.values()),
        k=1
    )[0]


# ==========================================
# GENERATE ONE NAME
# ==========================================

def generate_one(
    model,
    constraints,
    minimum,
    maximum,
    exact
):

    required_position = max(
        constraints.keys(),
        default=1
    )

    target_length = select_length(
        model,
        max(minimum, required_position),
        maximum,
        exact
    )

    if target_length < required_position:
        raise ValueError(
            "Selected length character position "
            "constraint se chhoti hai."
        )

    result = ""

    for position in range(1, target_length + 1):

        if position in constraints:

            result += constraints[position]

        else:

            result += generate_character(
                result,
                model
            )

    return result


# ==========================================
# MAIN API
# ==========================================

def rg(command):

    (
        count,
        prefix,
        constraints,
        minimum,
        maximum,
        exact,
        pattern
    ) = parse_command(command)

    db = load_db()

    names = db.get("names", [])

    if not isinstance(names, list) or not names:
        raise ValueError(
            "Training names database mein nahi hain."
        )

    model = build_model(names)

    generated = []
    generated_set = set()

    attempts = 0
    max_attempts = count * 200

    while (
        len(generated) < count
        and attempts < max_attempts
    ):

        name = generate_one(
            model,
            constraints,
            minimum,
            maximum,
            exact
        )

        attempts += 1

        if name not in generated_set:

            generated.append(name)
            generated_set.add(name)

    if len(generated) < count:

        raise RuntimeError(
            f"Unique names generate nahi ho paaye. "
            f"{len(generated)}/{count} bane. "
            "Quantity ya constraints kam karke try karo."
        )

    # Save latest pattern.
    # Existing names and feedback remain untouched.
    db["last_pattern"] = pattern or None

    save_db(db)

    # Export variables to caller's global namespace
    caller = inspect.currentframe().f_back

    try:

        for index, name in enumerate(generated, 1):

            caller.f_globals[
                f"{prefix}{index}"
            ] = name

        caller.f_globals[
            f"{prefix}all"
        ] = generated

    finally:
        del caller

    return generated
