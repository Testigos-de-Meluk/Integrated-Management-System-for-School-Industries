@module2
Feature: US 2.6 Reactivate deactivated products
  As an Administrador, I want to reactivate deactivated products so that they can be used again in
  new quotations and orders.

  Background:
    Given a product of the catalog
    And the product was deactivated

  Scenario: 2.6.1 An inactive product can be reactivated
    Given the Administrador is signed in
    When they look for the product in the catalog
    Then the product has the option "Activar"

  Scenario: 2.6.2 Reactivating gives back the status "Activo"
    Given the Administrador is signed in
    When they look for the product in the catalog
    And they activate it
    Then the catalog lists it as "Activo"

  Scenario: 2.6.3 A reactivated product can be quoted again
    Given the product was reactivated
    Then a potential customer can find it in the quotation portal
