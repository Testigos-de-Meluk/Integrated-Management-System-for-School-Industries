@module1
Feature: US 1.26 Home screen with what is pending today
  As a system user, I want a home screen with what is pending today so that I know where to start.

  Scenario: 1.26.1 The home shows the cards of the pending work
    Given the Administrador is signed in
    Then the home shows the cards "Cotizaciones por revisar", "O.T. pendientes de exportar a Odoo", "O.T. por conciliar (esperan despacho)", "O.T. atrasadas" and "Precios de WhatsApp por revisar"

  Scenario: 1.26.2 The home shows the process in 5 steps
    Given the Administrador is signed in
    Then the home shows "El proceso, paso a paso" with 5 steps

  Scenario: 1.26.3 The home shows the oldest pending tasks with a button
    Given a product of the catalog
    And a quotation requested with that product
    And the Administrador is signed in
    Then the home shows "Lo próximo por resolver" with a button for each task

  Scenario: 1.26.4 Administrators also see the recent activity
    Given the Administrador is signed in
    Then the home shows "Actividad reciente"

  Scenario: 1.26.5 Each role sees only what it is allowed
    Given the Operador is signed in
    Then the home shows "O.T. pendientes de exportar a Odoo"
    And the home does not show "Cotizaciones por revisar" or "Actividad reciente"
