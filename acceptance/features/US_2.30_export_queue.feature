@module2
Feature: US 2.30 Generated work orders enter the export queue
  As an Administrador, I want each generated work order to enter an export queue automatically so
  that it is not forgotten when registering the sales in Odoo.

  Background:
    Given a work order generated from an approved quotation

  Scenario: 2.30.1 A generated work order enters the queue
    Given the Operador is signed in
    When they open the menu "Exportación a Odoo"
    Then the queue lists the work order

  Scenario: 2.30.2 The queue shows its number and since when it waits
    Given the Operador is signed in
    When they open the menu "Exportación a Odoo"
    Then the queue shows the number of the work order and today's date

  Scenario: 2.30.3 A work order annulled before export leaves the queue
    Given the work order was annulled
    And the Operador is signed in
    When they open the menu "Exportación a Odoo"
    Then the queue does not list the work order

  Scenario: 2.30.4 A work order is never queued twice
    Given the Operador is signed in
    When they open the menu "Exportación a Odoo"
    Then the queue lists the work order exactly once
