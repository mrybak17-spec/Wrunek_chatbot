# ======================================================================================
#                                    INCLUDES
# ======================================================================================
from pathlib import Path

from lark import Lark, Token, Tree
from lark.exceptions import LarkError
from sqlalchemy.engine.base import Engine

from admin import admin_menu
from database import (
    AssignedClass,
    User,
    book_class,
    cancel_class,
    populate_db,
    prepare_db,
    retrieve_all_classes,
    retrieve_all_users,
    retrieve_user,
    retrieve_user_classes,
)


# ======================================================================================
#                                     NLP
# ======================================================================================
grammar: str = Path(__file__).with_name("grammar.txt").read_text(encoding="utf-8")
parser = Lark(grammar, parser="earley")

ADMIN_PASSWORD = "123"


def examples_for(classes: list[AssignedClass]) -> str:
    name = classes[0].name if classes else "calculus"
    return (
        "You can write for example:\n"
        "  What are my classes?\n"
        f"  Book {name}\n"
        f"  Cancel {name}\n"
        f"  Is {name} booked?\n"
        "Type quit to log out."
    )


def format_classes(classes: list[AssignedClass]) -> str:
    if not classes:
        return "You have no classes."

    lines = ["Your classes:"]
    for item in classes:
        state = "booked" if item.booked else "not booked"
        lines.append(
            f"  {item.name} - {item.term:%Y-%m-%d %H:%M}, room {item.room}, {state}, {item.taken}/{item.seats}"
        )
    return "\n".join(lines)


def class_label(classes: list[AssignedClass], name: str) -> str:
    for item in classes:
        if item.name.lower() == name.lower():
            return item.name
    return name


def process_query(eng: Engine, user: User, query: str) -> str:
    text = query.strip().lower().rstrip("?.!")
    classes = retrieve_user_classes(eng, user.nick)
    if not text:
        return examples_for(classes)

    try:
        tree = parser.parse(text)
    except LarkError:
        return "I do not understand this sentence.\n" + examples_for(classes)

    node: Tree | Token = tree.children[0]
    if not isinstance(node, Tree):
        return "I do not understand this sentence.\n" + examples_for(classes)

    if node.data == "list_question":
        return format_classes(classes)

    found = list(node.find_token("NAME"))
    if not found:
        return "I do not understand this sentence.\n" + examples_for(classes)

    name = found[0].value
    label = class_label(classes, name)

    if node.data == "book_question":
        result = book_class(eng, user.nick, name)
        if result == "ok":
            return f"{label} is booked."
        if result == "already":
            return f"{label} is already booked."
        if result == "full":
            return "FULL BOOKED"
        return "You do not have this class."

    if node.data == "cancel_question":
        result = cancel_class(eng, user.nick, name)
        if result == "ok":
            return f"Booking of {label} is cancelled."
        if result == "not_booked":
            return f"{label} is not booked."
        return "You do not have this class."

    if node.data == "status_question":
        match = next((item for item in classes if item.name.lower() == name.lower()), None)
        if match is None:
            return "You do not have this class."
        state = "booked" if match.booked else "not booked"
        return f"{match.name} is {state}."

    return "I do not understand this sentence.\n" + examples_for(classes)


def talk(eng: Engine, user: User) -> None:
    classes = retrieve_user_classes(eng, user.nick)
    print(f"\nHello {user.nick}.")
    print(examples_for(classes))

    while True:
        query = input("\n> ").strip()
        if query.lower() in {"quit", "exit", "bye"}:
            print("Logged out.")
            return
        print(process_query(eng, user, query))


def print_intro(eng: Engine) -> None:
    students = [user.nick for user in retrieve_all_users(eng) if user.role == "user"]
    print("===== POLYTECHNIC CLASS BOOKING =====")
    print("Log in first. Students:", ", ".join(students) or "-")
    print("Admin panel: login admin, password 123")
    print()
    print("After login you can write for example:")
    print('  "What are my classes?"')
    print('  "Book calculus"')
    print('  "Cancel calculus"')
    print('  "Is calculus booked?"')
    print()
    print("Type quit to exit.")


# ======================================================================================
#                                   MAIN
# ======================================================================================
def main() -> None:
    eng = prepare_db()
    if not retrieve_all_users(eng) and not retrieve_all_classes(eng):
        populate_db(eng)

    print_intro(eng)

    while True:
        nick = input("\nLogin: ").strip()
        if nick.lower() in {"quit", "exit"}:
            print("Bye.")
            break

        if nick.lower() == "admin":
            password = input("Password: ").strip()
            if password != ADMIN_PASSWORD:
                print("Wrong password.")
                continue

            admin = retrieve_user(eng, "admin")
            if admin is None:
                print("Admin account is missing.")
                continue

            admin_menu(eng, admin)
            continue

        user = retrieve_user(eng, nick)
        if user is None or user.role != "user":
            print("No such student.")
            continue

        talk(eng, user)


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("\nBye.")
