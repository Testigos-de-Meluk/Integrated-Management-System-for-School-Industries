"""Concrete creators of the two kinds of customer (Factory Method, NFR-05-01)."""

from abc import abstractmethod

from modules.customers.domain.customer import Customer, LegalEntity, NaturalPerson
from modules.customers.domain.exceptions import DuplicateTaxId
from modules.customers.ports.inbound.customer_use_cases import RegisterCustomerCommand
from modules.customers.ports.outbound.repositories import CustomerRepository
from modules.shared_kernel.application.entity_creator import EntityCreator
from modules.shared_kernel.ports.outbound.audit_logger import AuditLogger


class CustomerCreator(EntityCreator[RegisterCustomerCommand, Customer]):
    """What both have in common: two customers cannot have the same document or NIT."""

    def __init__(self, customers: CustomerRepository, audit_logger: AuditLogger) -> None:
        super().__init__(customers, audit_logger)
        self._customers = customers

    @abstractmethod
    def create_entity(self, data: RegisterCustomerCommand) -> Customer: ...

    def _ensure_unique(self, customer: Customer) -> Customer:
        # Only now is the document or NIT in its final format, so it can be compared.
        if self._customers.get_by_tax_id(customer.tax_id) is not None:
            raise DuplicateTaxId()
        return customer


class NaturalPersonCreator(CustomerCreator):
    def create_entity(self, data: RegisterCustomerCommand) -> NaturalPerson:
        return self._ensure_unique(NaturalPerson.register(**_fields(data)))


class LegalEntityCreator(CustomerCreator):
    def create_entity(self, data: RegisterCustomerCommand) -> LegalEntity:
        return self._ensure_unique(LegalEntity.register(**_fields(data)))


def _fields(data: RegisterCustomerCommand) -> dict[str, str | None]:
    return {
        "tax_id": data.tax_id,
        "name": data.name,
        "address": data.address,
        "primary_phone": data.primary_phone,
        "email": data.email,
        "commercial_contact": data.commercial_contact,
    }
