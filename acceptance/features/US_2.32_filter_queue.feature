@module2
Feature: US 2.32 Filter the work orders of the queue
  As an Operador, I want to filter the queue so that I find the work orders for a batch quickly.

  Background:
    Given a work order generated from an approved quotation
    And the Operador is signed in
    And they open the menu "Exportación a Odoo"

  Scenario: 2.32.1 Filter by generation date
    When they filter by "Generada desde" with "{today.iso}"
    And they filter by "Generada hasta" with "{today.iso}"
    And they filter by "Cliente" with "{order.customer_name}"
    And they search
    Then the list shows "{order.number}"

  Scenario: 2.32.2 Filter by customer
    When they filter by "Cliente" with "{order.customer_name}"
    And they search
    Then the list shows "{order.number}"

  Scenario: 2.32.3 Filter by O.T. number
    When they filter by "Número de O.T." with "{order.number}"
    And they search
    Then the list shows "{order.customer_name}"

  Scenario: 2.32.4 Combined filters keep only what meets all of them
    When they filter by "Generada hasta" with "{today.yesterday}"
    And they filter by "Número de O.T." with "{order.number}"
    And they search
    Then the screen says "No se encontraron órdenes con los filtros aplicados."

  Scenario: 2.32.5 No match says so
    When they filter by "Cliente" with "Cliente que no existe"
    And they search
    Then the screen says "No se encontraron órdenes con los filtros aplicados."
