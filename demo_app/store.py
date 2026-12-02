"""In-memory data for the demo app. ``reset()`` puts the seed data back, so every test starts clean."""
from dataclasses import asdict, dataclass, field
from decimal import Decimal
from itertools import count
import secrets
import threading

SEED_VEHICLES = [
    # make, model, year, mileage, price
    ("Toyota", "Camry SE", 2021, 34_200, "21900"),
    ("Honda", "Civic EX", 2020, 41_800, "18450"),
    ("Ford", "F-150 XLT", 2019, 62_300, "29900"),
    ("Toyota", "RAV4 LE", 2018, 71_500, "19750"),
    ("Chevrolet", "Malibu LT", 2017, 88_900, "12300"),
    ("Honda", "CR-V EX-L", 2022, 18_400, "28600"),
    ("Subaru", "Outback Premium", 2016, 104_000, "11900"),
    ("Ford", "Escape SE", 2021, 29_700, "20500"),
    ("Nissan", "Altima SV", 2019, 55_100, "15800"),
    ("Toyota", "Corolla LE", 2015, 121_300, "8900"),
]


@dataclass
class Vehicle:
    id: int
    make: str
    model: str
    year: int
    mileage: int
    price: Decimal
    status: str = "available"

    def to_dict(self):
        data = asdict(self)
        data["price"] = str(self.price)
        return data


@dataclass
class Application:
    id: int
    vehicle_id: int
    full_name: str
    email: str
    credit_score: int
    down_payment: Decimal
    term_months: int
    offers: list = field(default_factory=list)
    declines: list = field(default_factory=list)

    @property
    def status(self):
        return "approved" if self.offers else "declined"

    def to_dict(self):
        data = asdict(self)
        data["down_payment"] = str(self.down_payment)
        data["status"] = self.status
        return data


class Store:
    def __init__(self):
        self._lock = threading.Lock()
        self.reset()

    def reset(self):
        with self._lock:
            self._vehicle_ids = count(1)
            self._application_ids = count(1001)
            self.vehicles = {}
            self.applications = {}
            self.sessions = set()
            for make, model, year, mileage, price in SEED_VEHICLES:
                self._add_vehicle(make, model, year, mileage, Decimal(price))

    def _add_vehicle(self, make, model, year, mileage, price):
        vehicle = Vehicle(next(self._vehicle_ids), make, model, year, mileage, price)
        self.vehicles[vehicle.id] = vehicle
        return vehicle

    def add_vehicle(self, make, model, year, mileage, price):
        with self._lock:
            return self._add_vehicle(make, model, year, mileage, Decimal(price))

    def add_application(self, **fields):
        with self._lock:
            application = Application(next(self._application_ids), **fields)
            self.applications[application.id] = application
            return application

    def new_session(self):
        token = secrets.token_urlsafe(24)
        with self._lock:
            self.sessions.add(token)
        return token

    def has_session(self, token):
        with self._lock:
            return token in self.sessions

    def end_session(self, token):
        with self._lock:
            self.sessions.discard(token)

    def mark_sold(self, vehicle):
        with self._lock:
            vehicle.status = "sold"

    def search(self, make=None, max_price=None, min_year=None, max_mileage=None, sort="price_asc"):
        found = [v for v in self.vehicles.values() if v.status == "available"]
        if make:
            found = [v for v in found if v.make.lower() == make.lower()]
        if max_price is not None:
            found = [v for v in found if v.price <= max_price]
        if min_year is not None:
            found = [v for v in found if v.year >= min_year]
        if max_mileage is not None:
            found = [v for v in found if v.mileage <= max_mileage]
        orders = {
            "price_asc": (lambda v: (v.price, v.id), False),
            "price_desc": (lambda v: (v.price, -v.id), True),
            "year_desc": (lambda v: (v.year, -v.id), True),
            "mileage_asc": (lambda v: (v.mileage, v.id), False),
        }
        if sort not in orders:
            raise ValueError(f"Unknown sort '{sort}'")
        key, reverse = orders[sort]
        return sorted(found, key=key, reverse=reverse)

    def makes(self):
        return sorted({v.make for v in self.vehicles.values() if v.status == "available"})
