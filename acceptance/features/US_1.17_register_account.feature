@module1
Feature: US 1.17 Register new user accounts
  As an Administrador, I want to register new user accounts so that I can grant platform access to
  the employees who need it.

  Background:
    Given the Administrador is signed in
    And they open the form to create an account

  Scenario: 1.17.1 The form asks for name, email, position, role and initial password
    Then the form has the mandatory fields "Nombre completo *", "Correo electrónico *", "Cargo *" and "Rol *"
    And the form offers to generate the password or enter it manually

  Scenario: 1.17.2 Only the three fixed roles are offered
    Then the role options are exactly "Superadministrador", "Administrador" and "Operador"

  Scenario: 1.17.3 A missing mandatory field blocks the registration
    When they press "Crear cuenta" in the form
    Then the message "Este campo es obligatorio." is shown
    And the form is still open

  Scenario: 1.17.4 An email already registered is refused
    Given an active Operador account
    When they fill the account form with the email "{account.email}"
    Then the message "El correo electrónico ya se encuentra registrado en el sistema" is shown

  Scenario: 1.17.5 An invalid email is refused
    When they fill the account form with the email "correo-sin-arroba"
    Then the message "Ingrese un correo electrónico válido." is shown
    And the form is still open

  Scenario: 1.17.6 A manual password must meet the policy
    When they fill the account form with the manual password "debil"
    Then the password is marked invalid with the policy "Mínimo 8 caracteres"
    And the form is still open

  Scenario: 1.17.7 A generated password meets the policy
    When they create an account with a generated password
    Then the new user can sign in with the password from the email

  Scenario: 1.17.8 A valid account is created "Activo"
    When they create an account with a generated password
    Then the accounts list shows it as "Activo"

  Scenario: 1.17.9 The new user receives their credentials by email
    When they create an account with a generated password
    Then the new user receives the email "IMSI · Tu cuenta de acceso"
