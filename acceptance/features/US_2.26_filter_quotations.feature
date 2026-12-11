@module2
Feature: US 2.26 Filter the preliminary quotations
  As an Administrador, I want to filter the quotations so that I find the one to manage quickly.

  Background:
    Given a quotation requested in the portal
    And the Administrador is signed in
    And they open the menu "Cotizaciones"

  Scenario: 2.26.1 Filter by date of issue
    When they filter by "Emitida desde" with "{today.iso}"
    And they filter by "Emitida hasta" with "{today.iso}"
    And they filter by "Solicitante" with "{quotation.requester_email}"
    And they search
    Then the list shows "{quotation.number}"

  Scenario: 2.26.2 Filter by requester
    When they filter by "Solicitante" with "{quotation.requester_email}"
    And they search
    Then the list shows "{quotation.number}"

  Scenario: 2.26.3 Filter by product
    When they filter by "Producto" with "{world.product.code}"
    And they search
    Then the list shows "{quotation.number}"

  Scenario: 2.26.4 Filter by status
    When they filter by "Solicitante" with "{quotation.requester_email}"
    And they filter by "Estado" with "Aprobada"
    And they search
    Then the list does not show "{quotation.number}"

  Scenario: 2.26.5 Combined filters keep only what meets all of them
    When they filter by "Producto" with "{world.product.code}"
    And they filter by "Estado" with "Pendiente de revisión"
    And they search
    Then the list shows "{quotation.number}"
    And every row of the list shows "Pendiente de revisión"

  Scenario: 2.26.6 No match says so
    When they filter by "Solicitante" with "nadie.existe@example.com"
    And they search
    Then the screen says "No se encontraron cotizaciones con los filtros aplicados."
