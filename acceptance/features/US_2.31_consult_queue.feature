@module2
Feature: US 2.31 Consult the queue of work orders pending export
  As an Operador, I want to consult the queue of work orders pending export so that I know which
  ones can be exported to the accounting system.

  Background:
    Given a work order generated from an approved quotation
    And the Operador is signed in
    And they open the menu "Exportación a Odoo"

  Scenario: 2.31.1 The queue lists the work orders pending export
    When they filter by "Número de O.T." with "{order.number}"
    And they search
    Then the list shows "{order.number}"

  Scenario: 2.31.2 Each entry shows O.T., quotation, date, customer, products and agreed date
    When they filter by "Número de O.T." with "{order.number}"
    And they search
    Then the list has the columns "Orden de trabajo", "Generada", "Cliente", "Productos" and "Entrega acordada"
    And the row of "{order.number}" shows "{order.quotation_number}"
    And the row of "{order.number}" shows "{order.customer_name}"

  @manual
  Scenario: 2.31.3 An empty queue says so
    Given no work order is pending export
    Then the screen says "No hay órdenes de trabajo pendientes de exportar."
