# =======================================================================
#                                  IMPORTS
# =======================================================================
from datetime import datetime

from sqlalchemy.engine.base import Engine

from database import (
    User,
    add_class,
    add_user,
    delete_class,
    delete_user,
    give_class,
    retrieve_all_classes,
    retrieve_all_users,
    retrieve_user_classes,
    take_class,
)

# =======================================================================
#                                  ACTIONS
# =======================================================================


def overview(eng: Engine) -> None:
    print("\nUsers:")
    for u in retrieve_all_users(eng):
        classes = ", ".join(
            c.name + (" (booked)" if c.booked else "") for c in retrieve_user_classes(eng, u.nick)
        )
        print(f"  {u.nick} [{u.role}]: {classes or '-'}")
    print("\nClasses:")
    for c in retrieve_all_classes(eng):
        print(f"  {c.name} - {c.term:%Y-%m-%d %H:%M}, room {c.room}, {c.taken}/{c.seats}")


def create_class(eng: Engine) -> None:
    name = input("Class name: ").strip()
    try:
        term = datetime.strptime(input("Term (YYYY-MM-DD HH:MM): ").strip(), "%Y-%m-%d %H:%M")
    except ValueError:
        print("Wrong date format, example: 2027-01-15 09:00")
        return
    room = input("Room: ").strip()
    try:
        seats = int(input("Seats: ").strip())
    except ValueError:
        print("Seats must be a number, example: 1")
        return

    result = add_class(eng, name, term, room, seats)
    print({
        "ok": "Class created.",
        "empty": "Name and room cannot be empty.",
        "bad_seats": "Seats must be at least 1.",
        "duplicate": "A class with this name already exists.",
        "room_busy": "This room is already taken at that time.",
    }[result])


def give(eng: Engine) -> None:
    result = give_class(eng, input("Student nick: "), input("Class name: "))
    print({
        "ok": "Class given.",
        "no_user": "No such user.",
        "no_class": "No such class.",
        "already": "The student already has this class.",
    }[result])


# =======================================================================
#                                  MENU
# =======================================================================


def admin_menu(eng: Engine, admin: User) -> None:
    while True:
        print("\n===== ADMIN PANEL =====")
        print("1 - Create user")
        print("2 - Delete user")
        print("3 - Create class")
        print("4 - Delete class")
        print("5 - Give class")
        print("6 - Take class")
        print("7 - Show overview")
        print("0 - Log out")

        choice = input("Choose: ").strip()

        if choice == "1":
            nick, role = input("Nick: "), input("Role (user/admin) [user]: ").strip() or "user"
            print("User created." if add_user(eng, nick, role) else "Cannot create user (empty, bad role or duplicate).")
        elif choice == "2":
            nick = input("Nick: ")
            if nick.strip().lower() == admin.nick.lower():
                print("You cannot delete yourself.")
            else:
                print("User deleted." if delete_user(eng, nick) else "No such user.")
        elif choice == "3":
            create_class(eng)
        elif choice == "4":
            print("Class deleted." if delete_class(eng, input("Class name: ")) else "No such class.")
        elif choice == "5":
            give(eng)
        elif choice == "6":
            print("Class taken." if take_class(eng, input("Student nick: "), input("Class name: ")) else "Nothing to take.")
        elif choice == "7":
            overview(eng)
        elif choice == "0":
            break
        else:
            print("Unknown option.")
