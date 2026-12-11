@module2
Feature: US 2.1 Consult the product catalog
  As an Operador, I want to consult the product catalog so that I know the company's current offer.

  Scenario: 2.1.1 The catalog is listed in pages
    Given the Operador is signed in
    When they open the menu "Catálogo"
    Then the list says how many results there are and is paginated

  Scenario: 2.1.2 Each product shows code, description, unit and status
    Given the Operador is signed in
    When they open the menu "Catálogo"
    Then the list has the columns "Código", "Descripción", "Unidad" and "Estado"

  Scenario: 2.1.3 Administrators can register, edit and change the status of products
    Given a product of the catalog
    And the Administrador is signed in
    When they look for the product in the catalog
    Then the screen offers "Nuevo producto"
    And the product has the option "Editar"
    And the product has the option "Desactivar"

  Scenario: 2.1.4 The Operador only reads the catalog
    Given a product of the catalog
    And the Operador is signed in
    When they look for the product in the catalog
    Then there is no "Nuevo producto" button
    And the product has no option to edit or change its status

  @manual
  Scenario: 2.1.5 Without products the catalog says so
    Given no product is registered
    Then the screen says "No hay productos registrados en el catálogo."
