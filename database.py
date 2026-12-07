# =====================================================================================
#                                    INCLUDES
# =====================================================================================
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, create_engine, inspect, select
from sqlalchemy.engine.base import Engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column


# =====================================================================================
#                                     DATA MODEL
# =====================================================================================
@dataclass
class User:
    nick: str
    role: str


@dataclass
class SchoolClass:
    name: str
    term: datetime
    room: str
    seats: int
    taken: int = 0


@dataclass
class AssignedClass:
    name: str
    term: datetime
    room: str
    booked: bool
    seats: int
    taken: int


example_users: list[User] = [
    User(nick="anna", role="user"),
    User(nick="bartek", role="user"),
    User(nick="celina", role="user"),
    User(nick="admin", role="admin"),
]

example_classes: list[SchoolClass] = [
    SchoolClass(name="calculus", term=datetime(2026, 3, 2, 8, 15), room="A101", seats=1),
    SchoolClass(name="physics", term=datetime(2026, 3, 2, 10, 15), room="A204", seats=2),
    SchoolClass(name="programming", term=datetime(2026, 3, 2, 12, 15), room="B12", seats=2),
    SchoolClass(name="electronics", term=datetime(2026, 3, 3, 8, 15), room="C3", seats=2),
    SchoolClass(name="mechanics", term=datetime(2026, 3, 3, 10, 15), room="C4", seats=2),
    SchoolClass(name="chemistry", term=datetime(2026, 3, 3, 12, 15), room="D1", seats=2),
    SchoolClass(name="databases", term=datetime(2026, 3, 4, 8, 15), room="B20", seats=2),
    SchoolClass(name="networks", term=datetime(2026, 3, 4, 10, 15), room="B21", seats=2),
    SchoolClass(name="algorithms", term=datetime(2026, 3, 4, 12, 15), room="B22", seats=2),
]

# Każdy student ma 3 zajęcia, na starcie żadne nie jest zarezerwowane.
example_assignments: list[tuple[str, str]] = [
    ("anna", "calculus"),
    ("anna", "physics"),
    ("anna", "programming"),
    ("bartek", "calculus"),
    ("bartek", "electronics"),
    ("bartek", "mechanics"),
    ("bartek", "chemistry"),
    ("celina", "databases"),
    ("celina", "networks"),
    ("celina", "algorithms"),
]


# =====================================================================================
#                                  DATABASE INTERFACE
# =====================================================================================
class DatabaseModel(DeclarativeBase):
    pass


class UserModel(DatabaseModel):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    nick: Mapped[str] = mapped_column(String(50), unique=True)
    role: Mapped[str] = mapped_column(String(20))

    def from_model(self) -> User:
        return User(nick=self.nick, role=self.role)


class ClassModel(DatabaseModel):
    __tablename__ = "classes"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    term: Mapped[datetime] = mapped_column(DateTime())
    room: Mapped[str] = mapped_column(String(20))
    seats: Mapped[int] = mapped_column(Integer())

    def from_model(self) -> SchoolClass:
        return SchoolClass(name=self.name, term=self.term, room=self.room, seats=self.seats)


class EnrollmentModel(DatabaseModel):
    __tablename__ = "enrollments"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    class_id: Mapped[int] = mapped_column(ForeignKey("classes.id"))
    booked: Mapped[bool] = mapped_column(Boolean(), default=False)


def _find_user(session: Session, nick: str) -> UserModel | None:
    return session.scalars(
        select(UserModel).where(UserModel.nick.ilike(nick.strip()))
    ).first()


def _find_class(session: Session, name: str) -> ClassModel | None:
    return session.scalars(
        select(ClassModel).where(ClassModel.name.ilike(name.strip()))
    ).first()


def prepare_db() -> Engine:
    Path("local").mkdir(parents=True, exist_ok=True)

    engine = create_engine("sqlite:///local/demo.db")
    inspector = inspect(engine)
    if inspector.has_table("classes"):
        columns = {column["name"] for column in inspector.get_columns("classes")}
        if "seats" not in columns:
            DatabaseModel.metadata.drop_all(engine)

    DatabaseModel.metadata.create_all(engine)
    return engine


def populate_db(eng: Engine) -> None:
    with Session(eng) as session:
        for user in example_users:
            session.add(UserModel(nick=user.nick, role=user.role))
        for course in example_classes:
            session.add(ClassModel(name=course.name, term=course.term, room=course.room, seats=course.seats))
        session.commit()

    for nick, class_name in example_assignments:
        give_class(eng, nick, class_name)


def add_user(eng: Engine, nick: str, role: str) -> bool:
    """Dodaje użytkownika. Nie pozwala na pusty nick, złą rolę ani duplikat."""
    nick = nick.strip()
    role = role.strip().lower()
    if not nick or role not in {"user", "admin"}:
        return False

    with Session(eng) as session:
        if _find_user(session, nick) is not None:
            return False

        session.add(UserModel(nick=nick, role=role))
        session.commit()
        return True


def delete_user(eng: Engine, nick: str) -> bool:
    """Usuwa użytkownika i jego przypisane zajęcia."""
    with Session(eng) as session:
        user = _find_user(session, nick)
        if user is None:
            return False

        enrollments = session.scalars(
            select(EnrollmentModel).where(EnrollmentModel.user_id == user.id)
        ).all()
        for item in enrollments:
            session.delete(item)

        session.delete(user)
        session.commit()
        return True


def add_class(eng: Engine, name: str, term: datetime, room: str, seats: int) -> str:
    """Dodaje zajęcia. Sala nie może być zajęta w tym samym terminie."""
    name = name.strip()
    room = room.strip()
    if not name or not room:
        return "empty"
    if seats < 1:
        return "bad_seats"

    with Session(eng) as session:
        if _find_class(session, name) is not None:
            return "duplicate"

        busy = session.scalars(
            select(ClassModel).where(
                ClassModel.room.ilike(room),
                ClassModel.term == term,
            )
        ).first()
        if busy is not None:
            return "room_busy"

        session.add(ClassModel(name=name, term=term, room=room, seats=seats))
        session.commit()
        return "ok"


def delete_class(eng: Engine, name: str) -> bool:
    """Usuwa zajęcia i przypisania studentów."""
    with Session(eng) as session:
        course = _find_class(session, name)
        if course is None:
            return False

        enrollments = session.scalars(
            select(EnrollmentModel).where(EnrollmentModel.class_id == course.id)
        ).all()
        for item in enrollments:
            session.delete(item)

        session.delete(course)
        session.commit()
        return True


def give_class(eng: Engine, nick: str, class_name: str) -> str:
    """Przypisuje studentowi zajęcia. Na starcie nie są zarezerwowane."""
    with Session(eng) as session:
        user = _find_user(session, nick)
        if user is None:
            return "no_user"

        course = _find_class(session, class_name)
        if course is None:
            return "no_class"

        existing = session.scalars(
            select(EnrollmentModel).where(
                EnrollmentModel.user_id == user.id,
                EnrollmentModel.class_id == course.id,
            )
        ).first()
        if existing is not None:
            return "already"

        session.add(EnrollmentModel(user_id=user.id, class_id=course.id, booked=False))
        session.commit()
        return "ok"


def take_class(eng: Engine, nick: str, class_name: str) -> bool:
    """Zabiera studentowi przypisane zajęcia."""
    with Session(eng) as session:
        user = _find_user(session, nick)
        course = _find_class(session, class_name)
        if user is None or course is None:
            return False

        item = session.scalars(
            select(EnrollmentModel).where(
                EnrollmentModel.user_id == user.id,
                EnrollmentModel.class_id == course.id,
            )
        ).first()
        if item is None:
            return False

        session.delete(item)
        session.commit()
        return True


def _taken(session: Session, class_id: int) -> int:
    rows = session.scalars(
        select(EnrollmentModel).where(
            EnrollmentModel.class_id == class_id,
            EnrollmentModel.booked.is_(True),
        )
    ).all()
    return len(rows)


def _set_booked(eng: Engine, nick: str, class_name: str, booked: bool) -> str:
    with Session(eng) as session:
        user = _find_user(session, nick)
        course = _find_class(session, class_name)
        if user is None or course is None:
            return "no_class"

        item = session.scalars(
            select(EnrollmentModel).where(
                EnrollmentModel.user_id == user.id,
                EnrollmentModel.class_id == course.id,
            )
        ).first()
        if item is None:
            return "no_class"
        if item.booked == booked:
            return "already" if booked else "not_booked"
        if booked and _taken(session, course.id) >= course.seats:
            return "full"

        item.booked = booked
        session.commit()
        return "ok"


def book_class(eng: Engine, nick: str, class_name: str) -> str:
    """Rezerwuje zajęcia, które student już ma przypisane."""
    return _set_booked(eng, nick, class_name, True)


def cancel_class(eng: Engine, nick: str, class_name: str) -> str:
    """Cofa rezerwację zajęć."""
    return _set_booked(eng, nick, class_name, False)


def retrieve_user(eng: Engine, nick: str) -> User | None:
    with Session(eng) as session:
        user = _find_user(session, nick)
        if user is None:
            return None
        return user.from_model()


def retrieve_all_users(eng: Engine) -> list[User]:
    with Session(eng) as session:
        users = session.scalars(select(UserModel).order_by(UserModel.id)).all()
        return [user.from_model() for user in users]


def retrieve_all_classes(eng: Engine) -> list[SchoolClass]:
    with Session(eng) as session:
        classes = session.scalars(
            select(ClassModel).order_by(ClassModel.term, ClassModel.id)
        ).all()
        return [
            SchoolClass(
                name=course.name,
                term=course.term,
                room=course.room,
                seats=course.seats,
                taken=_taken(session, course.id),
            )
            for course in classes
        ]


def retrieve_user_classes(eng: Engine, nick: str) -> list[AssignedClass]:
    with Session(eng) as session:
        rows = session.execute(
            select(ClassModel, EnrollmentModel)
            .join(EnrollmentModel, EnrollmentModel.class_id == ClassModel.id)
            .join(UserModel, UserModel.id == EnrollmentModel.user_id)
            .where(UserModel.nick.ilike(nick.strip()))
            .order_by(ClassModel.term)
        ).all()

        return [
            AssignedClass(
                name=course.name,
                term=course.term,
                room=course.room,
                booked=item.booked,
                seats=course.seats,
                taken=_taken(session, course.id),
            )
            for course, item in rows
        ]


if __name__ == "__main__":
    eng = prepare_db()
    if not retrieve_all_users(eng) and not retrieve_all_classes(eng):
        populate_db(eng)

    print("Baza danych jest gotowa.")
    for user in retrieve_all_users(eng):
        print(user)
        for item in retrieve_user_classes(eng, user.nick):
            print("   ", item)
