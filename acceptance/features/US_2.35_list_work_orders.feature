@module2
Feature: US 2.35 Consult the paginated list of work orders
  As an Operador, I want to consult the paginated list of work orders so that I control their
  lifecycle.

  Background:
    Given a work order generated from an approved quotation
    And the Operador is signed in
    And they open the menu "Órdenes de trabajo"

  Scenario: 2.35.1 The work orders are listed in pages
    Then the list says how many results there are and is paginated

  Scenario: 2.35.2 Each O.T. shows number, quotation, customer, products, agreed date and status
    When they filter by "Número de O.T." with "{order.number}"
    And they search
    Then the list has the columns "Número", "Cliente", "Productos", "Entrega acordada" and "Estado"
    And the row of "{order.number}" shows "{order.quotation_number}"
    And the row of "{order.number}" shows "Pendiente"

  Scenario: 2.35.3 The screen offers to generate, and each O.T. to edit and annul
    When they filter by "Número de O.T." with "{order.number}"
    And they search
    Then the screen offers the buttons "Generar O.T."
    And the row of "{order.number}" offers "Ver o editar"
    And the work order offers "Guardar cambios" and "Anular"

  @manual
  Scenario: 2.35.4 Without work orders the list says so
    Given no work order is registered
    Then the list says that there are no work orders
