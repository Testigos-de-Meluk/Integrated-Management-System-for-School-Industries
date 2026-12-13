from modules.products.domain.product import Product
from modules.products.ports.inbound.product_use_cases import RegisterProductCommand
from modules.shared_kernel.application.entity_creator import EntityCreator


class ProductCreator(EntityCreator[RegisterProductCommand, Product]):
    """Concrete creator (Factory Method, NFR-05-01)."""

    def create_entity(self, data: RegisterProductCommand) -> Product:
        return Product.register(data.code, data.name, data.unit_of_measure)
