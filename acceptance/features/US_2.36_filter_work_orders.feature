@module2
Feature: US 2.36 Filter the work orders
  As an Operador, I want to filter the work orders so that I find the one to manage quickly.

  Background:
    Given a work order generated from an approved quotation
    And the Operador is signed in
    And they open the menu "Órdenes de trabajo"

  Scenario: 2.36.1 Filter by O.T. number
    When they filter by "Número de O.T." with "{order.number}"
    And they search
    Then the list shows "{order.customer_name}"

  Scenario: 2.36.2 Filter by customer
    When they filter by "Cliente" with "{order.customer_name}"
    And they search
    Then the list shows "{order.number}"

  Scenario: 2.36.3 Filter by product
    When they filter by "Producto" with "{world.product.code}"
    And they search
    Then the list shows "{order.number}"

  Scenario: 2.36.4 Filter by agreed date and status
    When they filter by "Entrega acordada desde" with "{order.agreed_delivery_date}"
    And they filter by "Entrega acordada hasta" with "{order.agreed_delivery_date}"
    And they filter by "Estado" with "Pendiente"
    And they filter by "Cliente" with "{order.customer_name}"
    And they search
    Then the list shows "{order.number}"

  Scenario: 2.36.5 Combined filters keep only what meets all of them
    When they filter by "Número de O.T." with "{order.number}"
    And they filter by "Estado" with "Anulada"
    And they search
    Then the list does not show "{order.number}"

  Scenario: 2.36.6 No match says so
    When they filter by "Cliente" with "Cliente que no existe"
    And they search
    Then the screen says "No se encontraron órdenes de trabajo con los filtros aplicados."
