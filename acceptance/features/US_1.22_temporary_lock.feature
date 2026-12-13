@module1
Feature: US 1.22 Temporary lock after repeated failed attempts
  As a system user, I want my account to be locked temporarily after repeated failed attempts
  so that nobody can guess my password.

  Scenario: 1.22.1 The third failure locks the account for 15 minutes
    Given an active Operador account
    When they enter a wrong password 3 times
    And they enter their email address and password
    Then the message "Cuenta bloqueada temporalmente por intentos fallidos. Intente de nuevo en 15 minutos" is shown

  Scenario: 1.22.2 While locked, even the right password is refused
    Given an active Operador account
    And the account was locked after 3 failed attempts
    When they enter their email address and password
    Then the message "Cuenta bloqueada temporalmente por intentos fallidos. Intente de nuevo en 15 minutos" is shown

  @manual
  Scenario: 1.22.3 After 15 minutes the person can enter again
    Given an active Operador account
    And the account was locked after 3 failed attempts
    When 15 minutes pass and they enter their email address and password
    Then the screen asks for the 6-digit code of the authenticator app

  Scenario: 1.22.4 A successful login resets the failed attempts
    Given an active Operador account
    And the account has already linked its authenticator app
    When they enter a wrong password 2 times
    And they sign in correctly and sign out
    And they enter a wrong password 2 times
    And they enter their email address and password
    Then the screen asks for the 6-digit code of the authenticator app

  Scenario: 1.22.5 The lock is recorded in the activity log
    Given an active Operador account
    And the account was locked after 3 failed attempts
    Then the activity log has a "Bloqueo de cuenta" entry for the account
