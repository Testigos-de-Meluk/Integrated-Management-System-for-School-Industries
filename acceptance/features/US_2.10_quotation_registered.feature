@module2
Feature: US 2.10 Each quotation of the assistant is registered
  As an Administrador, I want each quotation of the virtual assistant to be registered so that it can
  be managed afterwards.

  Background:
    Given a quotation requested in the portal
    And the Administrador is signed in

  Scenario: 2.10.1 The quotation appears in the quotations tray
    When they open the menu "Cotizaciones"
    And they filter by "Solicitante" with "{quotation.requester_email}"
    And they search
    Then the list shows "{quotation.number}"

  Scenario: 2.10.2 It shows the contact, products, total and date
    When they open the quotation
    Then the quotation shows the contact details, the products, the total and the date of the request

  Scenario: 2.10.3 It starts "Pendiente de revisión"
    When they open the quotation
    Then the quotation shows the status "Pendiente de revisión"
