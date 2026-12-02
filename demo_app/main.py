"""A small fictional used-car marketplace, built only to be tested.

- Shop site: search cars, open a car, apply for financing; the application is sent to
  three fictional lenders and the approved offers are shown.
- Admin site: log in, add a car, mark a car as sold, see the loan applications.
- JSON API under /api for the same data (writes need the admin API key).

Run it with:  uvicorn demo_app.main:app --reload
"""
from decimal import Decimal, InvalidOperation
import os
from pathlib import Path
import re

from fastapi import FastAPI, Form, Header, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

from .lending import MIN_AMOUNT_FINANCED, TERMS, send_to_lenders
from .store import Store

ADMIN_USER = os.environ.get("DEMO_ADMIN_USER", "admin")
ADMIN_PASSWORD = os.environ.get("DEMO_ADMIN_PASSWORD", "demo-admin-pass")
ADMIN_API_KEY = os.environ.get("DEMO_ADMIN_API_KEY", "demo-admin-key")
SESSION_COOKIE = "admin_session"
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
SORTS = {"price_asc": "Price: low to high", "price_desc": "Price: high to low",
         "year_desc": "Year: newest first", "mileage_asc": "Mileage: lowest first"}
TEMPLATES = Jinja2Templates(directory=Path(__file__).parent / "templates")


def money(value):
    return f"${Decimal(value):,.2f}"


TEMPLATES.env.filters["money"] = money


class NewVehicle(BaseModel):
    make: str = Field(min_length=1, max_length=40)
    model: str = Field(min_length=1, max_length=60)
    year: int = Field(ge=1990, le=2027)
    mileage: int = Field(ge=0, le=500_000)
    price: Decimal = Field(gt=0, le=500_000, decimal_places=2)


class NewApplication(BaseModel):
    vehicle_id: int
    full_name: str
    email: str
    credit_score: int
    down_payment: Decimal
    term_months: int


def parse_int(text):
    try:
        return int(str(text).strip())
    except (TypeError, ValueError):
        return None


def parse_money(text):
    """Returns the amount as a Decimal, or None for anything that is not a finite number
    (Decimal accepts "NaN" and "Infinity", which cannot be compared with prices)."""
    try:
        value = Decimal(str(text).replace(",", "").replace("$", "").strip())
    except (InvalidOperation, TypeError):
        return None
    return value if value.is_finite() else None


def validate_application(vehicle, full_name, email, credit_score, down_payment, term_months):
    """Returns {field: message} for every invalid field; empty when the application is valid."""
    errors = {}
    if not full_name.strip():
        errors["full_name"] = "Full name is required"
    if not EMAIL.match(email.strip()):
        errors["email"] = "Enter a valid email address"
    if credit_score is None or not 300 <= credit_score <= 850:
        errors["credit_score"] = "Credit score must be between 300 and 850"
    if down_payment is None:
        errors["down_payment"] = "Enter a down payment amount (0 is allowed)"
    elif down_payment < 0:
        errors["down_payment"] = "Down payment must be 0 or more"
    elif vehicle.price - down_payment < MIN_AMOUNT_FINANCED:
        errors["down_payment"] = f"Amount financed must be at least {money(MIN_AMOUNT_FINANCED)}"
    if term_months not in TERMS:
        errors["term_months"] = "Choose a term of 36, 48, 60 or 72 months"
    return errors


def create_app(store=None):
    store = store or Store()
    app = FastAPI(title="Used car marketplace (demo)")
    app.state.store = store

    def is_admin(request):
        return store.has_session(request.cookies.get(SESSION_COOKIE))

    def require_api_key(key):
        if key is None:
            raise HTTPException(401, "Missing X-Api-Key header")
        if key != ADMIN_API_KEY:
            raise HTTPException(403, "Invalid API key")

    def vehicle_or_404(vehicle_id):
        vehicle = store.vehicles.get(vehicle_id)
        if vehicle is None:
            raise HTTPException(404, "Vehicle not found")
        return vehicle

    # ---- Shop site -------------------------------------------------------------------------
    @app.get("/")
    def search_page(request: Request, make: str = "", max_price: str = "", min_year: str = "", sort: str = "price_asc"):
        sort = sort if sort in SORTS else "price_asc"
        vehicles = store.search(make=make or None, max_price=parse_money(max_price) if max_price else None,
                                min_year=parse_int(min_year) if min_year else None, sort=sort)
        return TEMPLATES.TemplateResponse(request, "search.html", {
            "vehicles": vehicles, "makes": store.makes(), "sorts": SORTS,
            "query": {"make": make, "max_price": max_price, "min_year": min_year, "sort": sort}})

    @app.get("/vehicles/{vehicle_id}")
    def vehicle_page(request: Request, vehicle_id: int):
        vehicle = vehicle_or_404(vehicle_id)
        return TEMPLATES.TemplateResponse(request, "vehicle.html", {"vehicle": vehicle})

    @app.get("/vehicles/{vehicle_id}/apply")
    def apply_page(request: Request, vehicle_id: int):
        vehicle = vehicle_or_404(vehicle_id)
        if vehicle.status != "available":
            return RedirectResponse(f"/vehicles/{vehicle_id}", status_code=303)
        return TEMPLATES.TemplateResponse(request, "apply.html", {
            "vehicle": vehicle, "terms": TERMS, "errors": {}, "form": {"term_months": "60"}})

    @app.post("/vehicles/{vehicle_id}/apply")
    def submit_application(request: Request, vehicle_id: int, full_name: str = Form(""), email: str = Form(""),
                           credit_score: str = Form(""), down_payment: str = Form(""), term_months: str = Form("")):
        vehicle = vehicle_or_404(vehicle_id)
        if vehicle.status != "available":
            return RedirectResponse(f"/vehicles/{vehicle_id}", status_code=303)
        score, down, term = parse_int(credit_score), parse_money(down_payment), parse_int(term_months)
        errors = validate_application(vehicle, full_name, email, score, down, term)
        if errors:
            form = {"full_name": full_name, "email": email, "credit_score": credit_score,
                    "down_payment": down_payment, "term_months": term_months}
            return TEMPLATES.TemplateResponse(request, "apply.html", {
                "vehicle": vehicle, "terms": TERMS, "errors": errors, "form": form}, status_code=422)
        application = create_application(vehicle, full_name.strip(), email.strip(), score, down, term)
        return RedirectResponse(f"/applications/{application.id}", status_code=303)

    @app.get("/applications/{application_id}")
    def result_page(request: Request, application_id: int):
        application = store.applications.get(application_id)
        if application is None:
            raise HTTPException(404, "Application not found")
        vehicle = store.vehicles[application.vehicle_id]
        return TEMPLATES.TemplateResponse(request, "result.html", {"application": application, "vehicle": vehicle})

    def create_application(vehicle, full_name, email, score, down, term):
        offers, declines = send_to_lenders(score, term, vehicle.year, vehicle.price, down)
        return store.add_application(vehicle_id=vehicle.id, full_name=full_name, email=email, credit_score=score,
                                     down_payment=down, term_months=term, offers=offers, declines=declines)

    # ---- Admin site ------------------------------------------------------------------------
    @app.get("/admin/login")
    def admin_login_page(request: Request):
        return TEMPLATES.TemplateResponse(request, "admin_login.html", {"error": None})

    @app.post("/admin/login")
    def admin_login(request: Request, username: str = Form(""), password: str = Form("")):
        if username != ADMIN_USER or password != ADMIN_PASSWORD:
            return TEMPLATES.TemplateResponse(request, "admin_login.html",
                                              {"error": "Invalid username or password"}, status_code=401)
        response = RedirectResponse("/admin", status_code=303)
        response.set_cookie(SESSION_COOKIE, store.new_session(), httponly=True, samesite="lax")
        return response

    @app.post("/admin/logout")
    def admin_logout(request: Request):
        store.end_session(request.cookies.get(SESSION_COOKIE))
        response = RedirectResponse("/admin/login", status_code=303)
        response.delete_cookie(SESSION_COOKIE)
        return response

    @app.get("/admin")
    def admin_vehicles(request: Request):
        if not is_admin(request):
            return RedirectResponse("/admin/login", status_code=303)
        vehicles = sorted(store.vehicles.values(), key=lambda v: v.id)
        return TEMPLATES.TemplateResponse(request, "admin_vehicles.html", {"vehicles": vehicles})

    @app.get("/admin/vehicles/new")
    def admin_new_vehicle_page(request: Request):
        if not is_admin(request):
            return RedirectResponse("/admin/login", status_code=303)
        return TEMPLATES.TemplateResponse(request, "admin_new_vehicle.html", {"errors": [], "form": {}})

    @app.post("/admin/vehicles/new")
    def admin_add_vehicle(request: Request, make: str = Form(""), model: str = Form(""), year: str = Form(""),
                          mileage: str = Form(""), price: str = Form("")):
        if not is_admin(request):
            return RedirectResponse("/admin/login", status_code=303)
        form = {"make": make, "model": model, "year": year, "mileage": mileage, "price": price}
        try:
            data = NewVehicle(make=make.strip(), model=model.strip(), year=parse_int(year),
                              mileage=parse_int(mileage), price=parse_money(price))
        except ValueError as error:
            fields = sorted({str(e["loc"][0]) for e in error.errors()})
            messages = [f"Check the {name}" for name in fields]
            return TEMPLATES.TemplateResponse(request, "admin_new_vehicle.html",
                                              {"errors": messages, "form": form}, status_code=422)
        store.add_vehicle(**data.model_dump())
        return RedirectResponse("/admin", status_code=303)

    @app.post("/admin/vehicles/{vehicle_id}/sold")
    def admin_mark_sold(request: Request, vehicle_id: int):
        if not is_admin(request):
            return RedirectResponse("/admin/login", status_code=303)
        store.mark_sold(vehicle_or_404(vehicle_id))
        return RedirectResponse("/admin", status_code=303)

    @app.get("/admin/applications")
    def admin_applications(request: Request):
        if not is_admin(request):
            return RedirectResponse("/admin/login", status_code=303)
        applications = sorted(store.applications.values(), key=lambda a: a.id, reverse=True)
        return TEMPLATES.TemplateResponse(request, "admin_applications.html",
                                          {"applications": applications, "vehicles": store.vehicles})

    # ---- JSON API --------------------------------------------------------------------------
    @app.get("/api/vehicles")
    def api_search(make: str | None = None, max_price: Decimal | None = None, min_year: int | None = None,
                   max_mileage: int | None = None, sort: str = "price_asc"):
        if sort not in SORTS:
            raise HTTPException(400, f"sort must be one of: {', '.join(SORTS)}")
        found = store.search(make=make, max_price=max_price, min_year=min_year, max_mileage=max_mileage, sort=sort)
        return {"count": len(found), "vehicles": [v.to_dict() for v in found]}

    @app.get("/api/vehicles/{vehicle_id}")
    def api_vehicle(vehicle_id: int):
        return vehicle_or_404(vehicle_id).to_dict()

    @app.post("/api/vehicles", status_code=201)
    def api_add_vehicle(body: NewVehicle, x_api_key: str | None = Header(None)):
        require_api_key(x_api_key)
        return store.add_vehicle(**body.model_dump()).to_dict()

    @app.post("/api/vehicles/{vehicle_id}/sold")
    def api_mark_sold(vehicle_id: int, x_api_key: str | None = Header(None)):
        require_api_key(x_api_key)
        vehicle = vehicle_or_404(vehicle_id)
        store.mark_sold(vehicle)
        return vehicle.to_dict()

    @app.post("/api/applications", status_code=201)
    def api_apply(body: NewApplication):
        vehicle = vehicle_or_404(body.vehicle_id)
        if vehicle.status != "available":
            raise HTTPException(409, "Vehicle is already sold")
        errors = validate_application(vehicle, body.full_name, body.email, body.credit_score,
                                      body.down_payment, body.term_months)
        if errors:
            return JSONResponse({"errors": errors}, status_code=422)
        application = create_application(vehicle, body.full_name.strip(), body.email.strip(), body.credit_score,
                                         body.down_payment, body.term_months)
        return application.to_dict()

    @app.get("/api/applications/{application_id}")
    def api_application(application_id: int):
        application = store.applications.get(application_id)
        if application is None:
            raise HTTPException(404, "Application not found")
        return application.to_dict()

    return app


app = create_app()
