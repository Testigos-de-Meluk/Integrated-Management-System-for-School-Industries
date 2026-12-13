@module2
Feature: US 2.16 Register new customers
  As an Operador, I want to register new customers so that I can associate them with quotes,
  orders and inquiries.

  Scenario: 2.16.1 The form starts by choosing natural or legal person
    Given the Operador is signed in
    When they open the form to register a customer
    Then the form asks for the type of customer "Persona natural" or "Persona jurídica"

  Scenario: 2.16.2 The mandatory fields depend on the type
    Given the Operador is signed in
    When they open the form to register a customer
    Then the form has the mandatory fields "Razón social *", "NIT *", "Dirección (fiscal o de domicilio) *", "Teléfono principal *" and "Correo electrónico *"

  Scenario: 2.16.3 A missing mandatory field blocks the registration
    Given the Operador is signed in
    When they open the form to register a customer
    And they save the customer form empty
    Then the message "Este campo es obligatorio." is shown
    And the form is still open

  Scenario: 2.16.4 An invalid email is refused
    Given the Operador is signed in
    When they fill the customer form with the email "compras-sin-arroba"
    Then the message "Ingrese un correo electrónico válido." is shown
    And the form is still open

  Scenario: 2.16.5 A NIT that already exists is refused
    Given a customer registered with a NIT
    And the Operador is signed in
    When they register a customer with the same NIT
    Then the message "ya se encuentra registrado" is shown

  Scenario: 2.16.6 A valid customer is created "Activo"
    Given the Operador is signed in
    When they register a new customer
    Then the customers list shows it as "Activo"
