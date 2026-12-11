@module2
Feature: US 2.27 Approve a preliminary quotation
  As an Administrador, I want to approve a preliminary quotation so that I can formalize the
  commercial conditions offered to the customer.

  Background:
    Given a quotation requested in the portal

  Scenario: 2.27.1 Approving changes the status to "Aprobada"
    Given the Administrador is signed in
    When they open the quotation
    And they approve it with a final price for every product and a dispatch date
    Then the quotation shows the status "Aprobada"

  Scenario: 2.27.2 The approval is recorded with its date and responsible user
    Given the Administrador is signed in
    When they open the quotation
    And they approve it with a final price for every product and a dispatch date
    Then the activity log records the approval by the Administrador

  Scenario: 2.27.3 The applicant receives the formal quotation by email
    Given the Administrador is signed in
    When they open the quotation
    And they approve it with a final price for every product and a dispatch date
    Then the applicant receives an email with the formal quotation attached

  Scenario: 2.27.4 An approved quotation cannot be changed
    Given the quotation was approved
    And the Administrador is signed in
    When they open the quotation
    Then it offers no option to modify, approve or reject it

  Scenario: 2.27.5 A rejected quotation cannot be approved
    Given the quotation was rejected
    And the Administrador is signed in
    When they open the quotation
    Then it offers no option to modify, approve or reject it

  Scenario: 2.27.6 An Operador cannot approve quotations
    Given the Operador is signed in
    Then the system refuses that they approve the quotation, with "No tiene permisos para realizar esta acción"

  Scenario: 2.27.7 It cannot be approved without every final price
    Given the Administrador is signed in
    When they open the quotation
    And they try to approve it without final prices
    Then the approval is blocked and says what is missing
