@module2
Feature: US 2.34 Export the selected work orders into one file for Odoo
  As an Operador, I want to export the selected work orders into a single import file for Odoo
  so that manual registration in the accounting system is faster and without errors.

  Background:
    Given a work order generated from an approved quotation

  Scenario: 2.34.1 Without a selection nothing can be exported
    Given the Operador is signed in
    When they open the menu "Exportación a Odoo"
    Then the screen says "Ninguna orden seleccionada."
    And "Generar archivo para Odoo" is disabled

  Scenario: 2.34.2 The selected work orders become one .xlsx file in Odoo's format
    Given the Operador is signed in
    When they export the work order to Odoo
    Then they get one .xlsx file whose first row has Odoo's sale order columns

  Scenario: 2.34.3 The file can be downloaded again
    Given the Operador is signed in
    When they export the work order to Odoo
    And they open the tab "Lotes exportados"
    Then the batch with the work order offers "Descargar de nuevo"

  @manual
  Scenario: 2.34.4 The export only creates a file; nothing is written to Odoo
    Given the Operador is signed in
    When they export the work order to Odoo
    Then Odoo has no new sale order until someone imports the file by hand

  Scenario: 2.34.5 The export is recorded with its batch
    Given the Operador is signed in
    When they export the work order to Odoo
    Then the activity log records the export of the batch with the work order

  Scenario: 2.34.6 Exported work orders become "Registrada en Odoo" and leave the queue
    Given the Operador is signed in
    When they export the work order to Odoo
    Then the work order shows the status "Registrada en Odoo"
    And the queue does not list the work order

  Scenario: 2.34.7 If the file cannot be generated, nothing is marked as exported
    Given a second work order generated from an approved quotation
    And the Operador is signed in
    When they select both work orders in the queue
    And the second work order is annulled by someone else meanwhile
    And they try to generate the file for Odoo
    Then an error explains the problem
    And the first work order is still waiting in the queue
