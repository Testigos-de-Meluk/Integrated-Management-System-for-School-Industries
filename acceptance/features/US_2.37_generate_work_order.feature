@module2
Feature: US 2.37 Generate a work order from an approved quotation
  As an Operador, I want to generate a work order from an approved quotation so that the approved
  job enters production.

  Background:
    Given an approved quotation without a customer
    And a customer registered with a NIT

  Scenario: 2.37.1 Only approved quotations without an active work order are offered
    Given another quotation still under review
    And the Operador is signed in
    When they open "Generar O.T."
    Then the approved quotation is offered
    And the quotation still under review is not offered

  Scenario: 2.37.2 A quotation without a customer requires choosing an active one
    Given the Operador is signed in
    When they open "Generar O.T." and choose the approved quotation
    Then the screen says "La cotización no tiene cliente"
    And "Generar O.T." stays disabled until they choose the customer

  Scenario: 2.37.3 The items and quantities are copied from the quotation
    Given the Operador is signed in
    When they generate the work order choosing the customer
    Then the work order lists the products of the quotation with quantity 40

  Scenario: 2.37.4 The agreed date defaults to the dispatch date and cannot be in the past
    Given the Operador is signed in
    When they open "Generar O.T." and choose the approved quotation
    Then the agreed delivery date is the dispatch date of the quotation
    And a date before today is not accepted

  Scenario: 2.37.5 It gets an OT number and starts "Pendiente"
    Given the Operador is signed in
    When they generate the work order choosing the customer
    Then the work order has a number like OT-YYYYMMDD-NNNNN
    And the work order shows the status "Pendiente"

  Scenario: 2.37.6 The creation is recorded in the activity log
    Given the Operador is signed in
    When they generate the work order choosing the customer
    Then the activity log records the creation of the work order

  Scenario: 2.37.7 A second active work order for the same quotation is refused
    Given the approved quotation already has a work order
    And the Operador is signed in
    When they open "Generar O.T."
    Then the approved quotation is not offered

  Scenario: 2.37.8 The new work order enters the export queue
    Given the Operador is signed in
    When they generate the work order choosing the customer
    Then the export queue lists the work order
