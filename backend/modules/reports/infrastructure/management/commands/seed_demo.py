"""Loads a believable demo data set (catalog, customers, quotations, work orders, one Odoo batch).

For the backup copy of IMSI that runs on a team laptop (``docker-compose.fallback.yml``) and for
rehearsals; never for the company's real data. Everything goes through the modules' inbound
ports, so it is validated and recorded in the activity log like any other change:

    docker compose ... exec backend python manage.py seed_demo

It refuses to run when the catalog already has products (run it on an empty system) and when
emails would really leave (an SMTP server other than Mailpit): approving and rejecting quotations
emails their requesters, whose addresses are synthetic (``example.com``).
"""

from datetime import UTC, datetime
from decimal import Decimal

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from modules.accounting_export.infrastructure.dependencies import export_queue
from modules.customers.domain.tax_id import nit_check_digit
from modules.customers.infrastructure.dependencies import customer_use_cases
from modules.customers.ports.inbound.customer_use_cases import RegisterCustomerCommand
from modules.products.infrastructure.dependencies import product_use_cases
from modules.products.ports.inbound.product_use_cases import ProductFilters, RegisterProductCommand
from modules.quotations.infrastructure.dependencies import quotation_requests, quotation_review
from modules.quotations.ports.inbound.quotation_requests import (
    RequestedItem,
    RequestQuotationCommand,
)
from modules.quotations.ports.inbound.quotation_review import ApproveQuotationCommand, ItemPrice
from modules.shared_kernel.domain.business_days import add_business_days
from modules.shared_kernel.domain.document_numbers import business_date
from modules.shared_kernel.domain.pagination import PageRequest
from modules.shared_kernel.domain.security import Actor, RoleType
from modules.work_orders.infrastructure.dependencies import work_order_management
from modules.work_orders.ports.inbound.work_order_management import GenerateWorkOrderCommand

# code, name, unit, demo unit price (COP, VAT included)
PRODUCTS = [
    ("SIL-101", "Silla universitaria con brazo abatible", "Unidad", 185_000),
    ("SIL-102", "Silla preescolar en polipropileno", "Unidad", 68_000),
    ("SIL-103", "Silla de profesor ergonómica", "Unidad", 320_000),
    ("PUP-101", "Pupitre bipersonal con portalibros", "Unidad", 410_000),
    ("MES-101", "Mesa trapezoidal para preescolar", "Unidad", 265_000),
    ("MES-102", "Mesa de profesor con cajón y llave", "Unidad", 540_000),
    ("MES-103", "Mesa de comedor escolar para 6 puestos", "Unidad", 780_000),
    ("TAB-101", "Tablero acrílico 120 x 240 cm", "Unidad", 395_000),
    ("EST-101", "Estante de biblioteca de 5 niveles", "Unidad", 620_000),
    ("CAS-101", "Casillero metálico de 12 puestos", "Unidad", 1_150_000),
    ("BAN-101", "Banco de laboratorio en acero inoxidable", "Unidad", 1_480_000),
    ("ESC-101", "Escritorio de rectoría en madera", "Unidad", 1_320_000),
]

# NIT without check digit, name, phone, contact (legal entities)
SCHOOLS = [
    ("900456781", "Colegio Nuevo Horizonte", "601 555 0101", "Marta Rojas, coordinadora"),
    ("900456782", "Institución Educativa San Martín", "601 555 0102", "Jorge Pérez, rector"),
    ("900456783", "Liceo Campestre Los Andes", "601 555 0103", "Paula Gómez, compras"),
    ("900456784", "Gimnasio Infantil Pequeños Genios", "601 555 0104", "Diana Ruiz, directora"),
]


class Command(BaseCommand):
    help = "Loads synthetic demo data through the use cases (empty systems with Mailpit only)."

    def handle(self, *args, **options):
        if "mailpit" not in settings.EMAIL_HOST:
            raise CommandError(
                "Los correos saldrían de verdad (EMAIL_HOST no es Mailpit). "
                "Este comando es solo para la copia de respaldo y los ensayos."
            )
        actor = Actor.for_role(RoleType.SUPERADMIN, display_name="Datos de demostración")
        products = product_use_cases()
        if products.list_products(actor, ProductFilters(), PageRequest(1, 1)).total > 0:
            raise CommandError("El catálogo ya tiene productos: ejecute esto en un sistema vacío.")
        with transaction.atomic():
            self._seed(actor)
        self.stdout.write(self.style.SUCCESS("Datos de demostración cargados."))

    def _seed(self, actor: Actor) -> None:
        catalog = product_use_cases()
        product = {}
        for code, name, unit, price in PRODUCTS:
            view = catalog.register_product(actor, RegisterProductCommand(code, name, unit))
            product[code] = (view.id, Decimal(price))

        directory = customer_use_cases()
        customers = []
        for index, (nit, name, phone, contact) in enumerate(SCHOOLS, start=1):
            view = directory.register_customer(
                actor,
                RegisterCustomerCommand(
                    customer_type="LEGAL_ENTITY",
                    tax_id=f"{nit}-{nit_check_digit(nit)}",
                    name=name,
                    address=f"Calle {20 + index} # {10 + index}-{30 + index}, Bogotá",
                    primary_phone=phone,
                    email=f"compras{index}@example.com",
                    commercial_contact=contact,
                ),
            )
            customers.append((view, nit))
        directory.register_customer(
            actor,
            RegisterCustomerCommand(
                customer_type="NATURAL_PERSON",
                tax_id="1012345678",
                name="Andrea Molina Prueba",
                address="Carrera 7 # 45-10, Bogotá",
                primary_phone="310 555 0199",
                email="andrea.molina@example.com",
            ),
        )

        # (customer index, [(product code, quantity)], outcome)
        requests = [
            (0, [("SIL-101", 40), ("TAB-101", 2)], "export_reconcile"),
            (1, [("PUP-101", 25), ("MES-102", 1)], "export_reconcile"),
            (2, [("SIL-102", 30), ("MES-101", 6)], "export"),
            (3, [("CAS-101", 2), ("EST-101", 3)], "work_order"),
            (0, [("SIL-103", 4), ("ESC-101", 1)], "approve"),
            (1, [("BAN-101", 6)], "reject"),
            (2, [("MES-103", 5), ("SIL-101", 30)], "pending"),
            (3, [("SIL-102", 20)], "pending"),
        ]
        today = business_date(datetime.now(UTC))
        review = quotation_review()
        orders = work_order_management()
        to_export, to_reconcile = [], []
        for number, (who, items, outcome) in enumerate(requests, start=1):
            customer, nit = customers[who]
            preliminary = quotation_requests().request_quotation(
                RequestQuotationCommand(
                    full_name=f"Solicitante de prueba {number}",
                    email=f"solicitante{number}@example.com",
                    phone=f"300 555 01{number:02d}",
                    items=tuple(RequestedItem(product[code][0], qty) for code, qty in items),
                    data_consent=True,
                    institution=customer.name,
                    tax_id=nit,
                ),
                source_ip=None,
            )
            if outcome == "pending":
                continue
            if outcome == "reject":
                review.reject_quotation(
                    actor, preliminary.id, "El presupuesto del colegio no alcanza este año."
                )
                continue
            detail = review.get_quotation(actor, preliminary.id)
            prices = tuple(
                ItemPrice(item.id, product[item.product_code][1]) for item in detail.items
            )
            review.approve_quotation(
                actor,
                preliminary.id,
                ApproveQuotationCommand(
                    prices=prices,
                    dispatch_date=add_business_days(today, 10),
                    commercial_terms="Pago a 30 días. Incluye transporte en Bogotá.",
                ),
            )
            if outcome == "approve":
                continue
            order = orders.generate(
                actor, GenerateWorkOrderCommand(preliminary.id, customer_id=customer.id)
            )
            if outcome in ("export", "export_reconcile"):
                to_export.append(order.id)
            if outcome == "export_reconcile":
                to_reconcile.append(order.id)

        export_queue().export(actor, frozenset(to_export))
        for order_id in to_reconcile:
            orders.reconcile(actor, order_id, today)
