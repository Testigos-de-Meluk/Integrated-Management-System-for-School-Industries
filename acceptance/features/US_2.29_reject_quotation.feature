@module2
Feature: US 2.29 Reject a preliminary quotation with a reason
  As an Administrador, I want to reject a preliminary quotation stating a reason so that I can
  discard requests that cannot be served.

  Background:
    Given a quotation requested in the portal

  Scenario: 2.29.1 Rejecting asks for a reason
    Given the Administrador is signed in
    When they open the quotation
    And they choose to reject it
    Then the dialog asks for "Motivo del rechazo"

  Scenario: 2.29.2 Without a reason it cannot be rejected
    Given the Administrador is signed in
    When they open the quotation
    And they choose to reject it
    And they confirm without a reason
    Then the message "El motivo es obligatorio." is shown

  Scenario: 2.29.3 With a reason it becomes "Rechazada" and is kept
    Given the Administrador is signed in
    When they open the quotation
    And they reject it with the reason "Fuera del presupuesto del colegio"
    Then the quotation shows the status "Rechazada"

  Scenario: 2.29.4 The rejection is recorded with its reason
    Given the Administrador is signed in
    When they open the quotation
    And they reject it with the reason "Fuera del presupuesto del colegio"
    Then the activity log records the rejection with the reason "Fuera del presupuesto del colegio"

  Scenario: 2.29.5 The applicant is told by email
    Given the Administrador is signed in
    When they open the quotation
    And they reject it with the reason "Fuera del presupuesto del colegio"
    Then the applicant receives an email about the rejection

  Scenario: 2.29.6 A rejected quotation cannot be modified or approved
    Given the quotation was rejected
    And the Administrador is signed in
    When they open the quotation
    Then it offers no option to modify, approve or reject it

  Scenario: 2.29.7 An Operador cannot reject quotations
    Given the Operador is signed in
    Then the system refuses that they reject the quotation, with "No tiene permisos para realizar esta acción"
