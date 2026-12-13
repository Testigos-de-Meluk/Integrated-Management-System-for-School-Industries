@module1
Feature: US 1.1 Log in with email address and password
  As a system user, I want to log in with my email address and password
  so that I can access the platform and carry out the activities of my position.

  Scenario: 1.1.1 Correct credentials lead to the code verification screen
    Given an active Operador account
    And the account has already linked its authenticator app
    When they enter their email address and password
    Then the screen asks for the 6-digit code of the authenticator app

  Scenario: 1.1.2 The password alone gives no access to any module
    Given an active Operador account
    And the account has already linked its authenticator app
    When they enter their email address and password
    And they open "/ordenes-trabajo" before entering the code
    Then the login screen is shown

  Scenario: 1.1.3 An unregistered email is refused with a neutral message
    When someone enters an email address that is not registered
    Then the message "Correo electrónico o contraseña incorrectos" is shown

  Scenario: 1.1.4 A wrong password gets the same message, without saying which input failed
    Given an active Operador account
    When they enter their email address with a wrong password
    Then the message "Correo electrónico o contraseña incorrectos" is shown

  Scenario: 1.1.5 Both fields are mandatory
    When someone presses Continuar with the email and password empty
    Then the message "Ingrese su correo electrónico." is shown
    And the message "Ingrese su contraseña." is shown

  Scenario: 1.1.6 Without a linked authenticator the person starts the pairing
    Given an active Operador account
    When they enter their email address and password
    Then the screen shows the pairing of the authenticator app

  Scenario: 1.1.7 A deactivated account cannot enter
    Given an active Operador account
    And the account was deactivated by an Administrador
    When they enter their email address and password
    Then the message "Su cuenta se encuentra desactivada. Contacte al administrador" is shown

  Scenario: 1.1.8 A locked account cannot enter, even with the right password
    Given an active Operador account
    And the account was locked after 3 failed attempts
    When they enter their email address and password
    Then the message "Cuenta bloqueada temporalmente por intentos fallidos" is shown
